from pathlib import Path
import hashlib
import numpy as np
import pandas as pd
import yaml


def _bucket(v: str) -> int:
    return int(hashlib.sha256(v.encode()).hexdigest()[:8], 16) % 100


def generate(config_path: str, output: str) -> dict[str, int]:
    cfg = yaml.safe_load(Path(config_path).read_text())
    d = cfg["data"]
    n = cfg["noise"]
    r = np.random.default_rng(d["seed"])
    anchor = pd.Timestamp("2026-12-01T00:00:00Z")
    cats = ["COFFEE", "BAKERY", "BISCUITS", "SNACKS", "BEVERAGES", "READY_MEAL"]

    stores = pd.DataFrame({
        "store_id": [f"S{i:03d}" for i in range(1, d["stores"] + 1)],
        "format": r.choice(["URBAN", "NEIGHBORHOOD", "TRANSIT", "FUEL"], d["stores"]),
        "region": r.choice(["CENTRAL", "NORTH", "SOUTH", "WEST"], d["stores"]),
    })

    customers = pd.DataFrame({
        "customer_id": [f"C{i:05d}" for i in range(1, d["customers"] + 1)],
        "home_store_id": r.choice(stores.store_id, d["customers"]),
        "loyalty_tier": r.choice(["BRONZE", "SILVER", "GOLD"], d["customers"], p=[0.65, 0.28, 0.07]),
        "marketing_consent": r.choice([True, False], d["customers"], p=[0.94, 0.06]),
    })
    customers["control_group"] = customers.customer_id.map(lambda x: _bucket(x) < d["control_percentage"])
    customers["hidden_segment"] = r.choice(["MORNING", "SNACK", "MEAL", "BEVERAGE", "PROMO"], d["customers"])
    cold = set(r.choice(customers.customer_id, int(d["customers"] * n["cold_customer_rate"]), replace=False))
    customers["cold_customer"] = customers.customer_id.isin(cold)
    # Deterministic demo accounts
    customers.loc[0, ["home_store_id", "loyalty_tier", "marketing_consent", "cold_customer"]] = ["S001", "GOLD", True, False]
    customers.loc[1, ["home_store_id", "loyalty_tier", "marketing_consent", "cold_customer"]] = ["S001", "BRONZE", False, False]

    products = pd.DataFrame({
        "product_id": [f"P{i:03d}" for i in range(1, d["products"] + 1)],
        "category": r.choice(cats, d["products"]),
        "unit_price": np.round(r.uniform(30, 300, d["products"]), 2),
    })
    products["unit_cost"] = np.round(products.unit_price * r.uniform(0.45, 0.78, d["products"]), 2)
    prod_idx = products.set_index("product_id")

    offers_list = []
    for i in range(d["offers"]):
        p = products.iloc[i % d["products"]]
        disc = float(round(r.uniform(10, min(40, p.unit_price * 0.25)), 2))
        margin = float(round(max(5.0, p.unit_price - p.unit_cost - disc), 2))
        offers_list.append((
            f"O{i+1:02d}", p.product_id, p.category, disc, margin,
            int(i % 3 == 0), 1 + (i % 3), 3, True
        ))
    offers = pd.DataFrame(
        offers_list,
        columns=[
            "offer_id", "product_id", "category", "discount_value",
            "post_discount_margin", "bundle_flag", "campaign_priority",
            "frequency_cap_7d", "campaign_active",
        ],
    )

    # Transactions
    tx, items = [], []
    cust_arr = customers.to_dict("records")
    for i in range(d["transactions"]):
        cust = cust_arr[int(r.integers(len(cust_arr)))]
        ts = anchor - pd.Timedelta(days=int(r.integers(d["history_days"])), minutes=int(r.integers(1440)))
        count = 1 if cust["cold_customer"] else int(r.integers(1, 5))
        ps = r.choice(products.product_id, count, replace=False)
        total = 0.0
        for p in ps:
            up = float(prod_idx.loc[p, "unit_price"])
            items.append((f"T{i:07d}", p, 1, up))
            total += up
        tx.append((f"T{i:07d}", cust["customer_id"], cust["home_store_id"], ts, float(round(total, 2))))
    transactions = pd.DataFrame(tx, columns=["transaction_id", "customer_id", "store_id", "transaction_timestamp", "basket_total"])
    transaction_items = pd.DataFrame(items, columns=["transaction_id", "product_id", "quantity", "unit_price"])

    # Inventory
    inv = []
    for s in stores.store_id:
        for _, p in products.iterrows():
            inv.append((s, p.product_id, 0 if r.random() < n["out_of_stock_rate"] else int(r.integers(1, 50)), anchor))
    inventory = pd.DataFrame(inv, columns=["store_id", "product_id", "quantity_available", "inventory_timestamp"])
    inv_lookup = inventory.set_index(["store_id", "product_id"])["quantity_available"].to_dict()

    # Exposures & Exact 7-day redemption target
    offer_arr = offers.to_dict("records")
    exposures = []
    for i in range(d["exposures"]):
        cust = cust_arr[int(r.integers(len(cust_arr)))]
        offer = offer_arr[int(r.integers(len(offer_arr)))]
        exposed = anchor - pd.Timedelta(days=int(r.integers(7, max(8, d["history_days"]))), minutes=int(r.integers(1440)))
        seg = cust["hidden_segment"]
        cat = offer["category"]
        seg_match = int(
            (seg == "MORNING" and cat in ("COFFEE", "BAKERY"))
            or (seg == "SNACK" and cat in ("SNACKS", "BISCUITS"))
            or (seg == "MEAL" and cat == "READY_MEAL")
            or (seg == "BEVERAGE" and cat == "BEVERAGES")
        )
        base = -2.2 + 1.6 * seg_match + 0.8 * (seg == "PROMO") + 0.02 * offer["discount_value"] + 0.25 * offer["campaign_priority"] + r.normal(0, 0.7)
        prob = 1.0 / (1.0 + np.exp(-base))
        redeemed = bool(r.random() < prob)
        if r.random() < n["label_flip_rate"]:
            redeemed = not redeemed

        # 85% of redemptions happen inside 7 days (y=1); 15% happen in days 8-12 (y=0)
        if redeemed:
            within_7d = bool(r.random() < 0.85)
            delay_days = int(r.integers(0, 7)) if within_7d else int(r.integers(7, 13))
            redeemed_at = exposed + pd.Timedelta(days=delay_days, hours=int(r.integers(1, 24)))
            y_7d = 1 if (redeemed_at >= exposed and redeemed_at < exposed + pd.Timedelta(days=7)) else 0
        else:
            redeemed_at = pd.NaT
            y_7d = 0

        clicked = bool(y_7d == 1 or r.random() < min(0.8, prob + 0.1))
        dismissed = bool((not clicked) and r.random() < 0.4)
        exposures.append((
            f"E{i:07d}", cust["customer_id"], cust["home_store_id"], offer["offer_id"],
            exposed, clicked, dismissed, redeemed_at, int(y_7d),
        ))
    exposure = pd.DataFrame(
        exposures,
        columns=["exposure_id", "customer_id", "store_id", "offer_id", "exposed_at", "clicked", "dismissed", "redeemed_at", "y_offer_redeemed_7d"],
    )

    # Local point-in-time training set (so local CLI train + evaluate work immediately)
    tx_agg = transactions.groupby("customer_id").agg(
        visit_count_30d=("transaction_id", "count"),
        average_basket_value_30d=("basket_total", "mean"),
        last_tx=("transaction_timestamp", "max"),
    ).reset_index()
    tx_items_cat = transaction_items.merge(products[["product_id", "category"]], on="product_id").merge(
        transactions[["transaction_id", "customer_id"]], on="transaction_id"
    )
    cc_agg = tx_items_cat.groupby(["customer_id", "category"]).size().reset_index(name="category_purchase_count_30d")
    c_tot = cc_agg.groupby("customer_id")["category_purchase_count_30d"].transform("sum").clip(lower=1)
    cc_agg["category_affinity_30d"] = (cc_agg["category_purchase_count_30d"] / c_tot).round(4)

    pit = exposure.merge(offers, on="offer_id", how="left").merge(
        customers[["customer_id", "loyalty_tier", "cold_customer"]], on="customer_id", how="left"
    ).merge(tx_agg, on="customer_id", how="left").merge(
        cc_agg, on=["customer_id", "category"], how="left"
    )
    pit["visit_count_30d"] = pit["visit_count_30d"].fillna(0).astype(int)
    pit["average_basket_value_30d"] = pit["average_basket_value_30d"].fillna(0.0).round(2)
    pit["days_since_last_visit"] = ((pit["exposed_at"] - pit["last_tx"]).dt.days.clip(lower=0)).fillna(999).astype(int)
    pit["category_affinity_30d"] = pit["category_affinity_30d"].fillna(0.0)
    pit["category_purchase_count_30d"] = pit["category_purchase_count_30d"].fillna(0).astype(int)
    pit["promotion_response_rate_90d"] = pit.groupby("customer_id")["y_offer_redeemed_7d"].transform(
        lambda s: s.shift(1).expanding().mean()
    ).fillna(0.0).round(4)
    pit["impressions_7d"] = pit.groupby(["customer_id", "offer_id"]).cumcount()
    pit["clicks_30d"] = pit.groupby(["customer_id", "offer_id"])["clicked"].transform(
        lambda s: s.shift(1).cumsum()
    ).fillna(0).astype(int)
    pit["redemptions_90d"] = pit.groupby(["customer_id", "offer_id"])["y_offer_redeemed_7d"].transform(
        lambda s: s.shift(1).cumsum()
    ).fillna(0).astype(int)
    pit["quantity_available"] = [
        inv_lookup.get((s, p), 0) for s, p in zip(pit["store_id"], pit["product_id"])
    ]
    pit = pit.rename(columns={"exposure_id": "decision_id"})
    pit_cols = [
        "decision_id", "customer_id", "store_id", "offer_id", "category", "loyalty_tier",
        "cold_customer", "exposed_at", "y_offer_redeemed_7d",
        "visit_count_30d", "average_basket_value_30d", "days_since_last_visit",
        "promotion_response_rate_90d", "category_affinity_30d", "category_purchase_count_30d",
        "discount_value", "post_discount_margin", "bundle_flag", "campaign_priority",
        "impressions_7d", "clicks_30d", "redemptions_90d", "quantity_available",
    ]
    point_in_time_df = pit[pit_cols].sort_values("exposed_at").reset_index(drop=True)

    out = Path(output)
    out.mkdir(parents=True, exist_ok=True)
    tables = {
        "customers": customers.drop(columns=["hidden_segment"]),
        "stores": stores,
        "products": products,
        "offers": offers,
        "transactions": transactions,
        "transaction_items": transaction_items,
        "offer_exposures": exposure,
        "inventory_latest": inventory,
        "point_in_time_training_set": point_in_time_df,
    }
    for name, df in tables.items():
        df.to_parquet(out / f"{name}.parquet", index=False)
    return {k: len(v) for k, v in tables.items()}
