import React, { useEffect, useState } from "react";
import {
  Award,
  BadgePercent,
  Bookmark,
  CheckCircle2,
  Coffee,
  Cookie,
  CupSoda,
  LogIn,
  LogOut,
  Package,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
  ShoppingBag,
  ShoppingCart,
  Sparkles,
  Store,
  TrendingUp,
  UserCheck,
  Utensils,
  X,
} from "lucide-react";

const createSessionId = () =>
  `POS-${Math.random().toString(36).slice(2, 7).toUpperCase()}`;

const CATEGORY_META = {
  COFFEE: {
    label: "Hot Coffee",
    Icon: Coffee,
    pill: "bg-amber-100 text-amber-900 border-amber-200",
  },
  BAKERY: {
    label: "Fresh Bakery",
    Icon: Utensils,
    pill: "bg-orange-100 text-orange-900 border-orange-200",
  },
  BISCUITS: {
    label: "Biscuits & Cookies",
    Icon: Cookie,
    pill: "bg-yellow-100 text-yellow-900 border-yellow-200",
  },
  SNACKS: {
    label: "Savory Snacks",
    Icon: Package,
    pill: "bg-emerald-100 text-emerald-900 border-emerald-200",
  },
  BEVERAGES: {
    label: "Cold Beverages",
    Icon: CupSoda,
    pill: "bg-sky-100 text-sky-900 border-sky-200",
  },
  READY_MEAL: {
    label: "Hot Meals",
    Icon: Utensils,
    pill: "bg-rose-100 text-rose-900 border-rose-200",
  },
};

const SUPPRESSION_LABELS = {
  ITEM_ALREADY_IN_BASKET: "Already in basket (duplicate avoided)",
  OUT_OF_STOCK: "Out of stock at this store",
  NO_CONSENT: "Member opted out of promotions",
  OPTED_OUT: "Member opted out of promotions",
  MARGIN_BELOW_FLOOR: "Below store margin requirement",
  FREQUENCY_CAP: "Weekly offer limit reached",
  CAMPAIGN_INACTIVE: "Promotion currently inactive",
};

const getCategoryLabel = (cat) => CATEGORY_META[cat]?.label || cat;

export default function App() {
  const [customers, setCustomers] = useState([]);
  const [products, setProducts] = useState([]);
  const [bootstrapLoading, setBootstrapLoading] = useState(true);

  // Auth State
  const [isLoggedIn, setIsLoggedIn] = useState(false);
  const [loginInput, setLoginInput] = useState("C00001");
  const [loginError, setLoginError] = useState("");

  // Active Shopper & Session State
  const [customerId, setCustomerId] = useState("");
  const [selectedCategory, setSelectedCategory] = useState("ALL");
  const [sessionId, setSessionId] = useState(createSessionId);
  const [basket, setBasket] = useState([]);
  const [decision, setDecision] = useState(null);
  const [offerStatus, setOfferStatus] = useState("idle");
  const [errorMsg, setErrorMsg] = useState("");
  const [bannerMsg, setBannerMsg] = useState("");
  const [dismissedIds, setDismissedIds] = useState([]);
  const [savedIds, setSavedIds] = useState([]);
  const [appliedOffer, setAppliedOffer] = useState(null);
  const [orderComplete, setOrderComplete] = useState(false);
  const [busy, setBusy] = useState(false);

  const activeCustomer = customers.find((c) => c.id === customerId);
  const storeId = activeCustomer?.storeId || "S001";
  const isOptedOut = activeCustomer?.optedOut === true;

  useEffect(() => {
    fetch("/api/bootstrap")
      .then((res) => res.json())
      .then((data) => {
        const custs = data.customers || [];
        const prods = data.products || [];
        setCustomers(custs);
        setProducts(prods);
        if (custs.length > 0) {
          setLoginInput(custs[0].id);
        }
      })
      .catch(() => {
        setErrorMsg("Unable to load store catalog. Please refresh the page.");
      })
      .finally(() => setBootstrapLoading(false));
  }, []);

  const postEvent = async (
    eventType,
    offerId = null,
    product = null,
    overrideCtx = null
  ) => {
    const cid = overrideCtx?.customerId || customerId;
    const sid = overrideCtx?.storeId || storeId;
    const sess = overrideCtx?.sessionId || sessionId;

    const res = await fetch("/api/events", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        event_id: `EVT_${Math.random().toString(36).slice(2, 10)}`,
        event_type: eventType,
        event_time: new Date().toISOString(),
        customer_id: cid,
        session_id: sess,
        store_id: sid,
        product_id: product?.id || null,
        offer_id: offerId,
        category: product?.category || null,
        quantity: product ? 1 : 0,
        unit_price: product ? product.unitPrice : 0,
      }),
    });
    if (!res.ok) {
      throw new Error("Could not update basket item.");
    }
  };

  const fetchDecisionFor = async (cid, sid, sess) => {
    if (!cid) return;
    setOfferStatus("loading");
    setErrorMsg("");
    try {
      const res = await fetch("/api/decide", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          customer_id: cid,
          store_id: sid,
          session_id: sess,
          max_offers: 5,
        }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        setOfferStatus("error");
        setErrorMsg("Promotional offers are temporarily unavailable.");
        return;
      }
      setDecision(data);
      setOfferStatus("ready");
    } catch {
      setOfferStatus("error");
      setErrorMsg("Unable to check promotional offers right now.");
    }
  };

  const startMemberSession = async (memberObj) => {
    const nextSession = createSessionId();
    const sid = memberObj.storeId || "S001";
    setCustomerId(memberObj.id);
    setSessionId(nextSession);
    setBasket([]);
    setDecision(null);
    setDismissedIds([]);
    setSavedIds([]);
    setAppliedOffer(null);
    setOrderComplete(false);
    setErrorMsg("");
    setBannerMsg("");
    setIsLoggedIn(true);

    if (!memberObj.optedOut) {
      await fetchDecisionFor(memberObj.id, sid, nextSession);
    } else {
      setOfferStatus("idle");
    }
  };

  const handleLoginSubmit = async (e) => {
    e.preventDefault();
    setLoginError("");
    const normalized = loginInput.trim().toUpperCase();
    const found = customers.find((c) => c.id.toUpperCase() === normalized);
    if (!found) {
      setLoginError(
        `Member ID "${loginInput}" not found. Please enter a valid 7Rewards ID.`
      );
      return;
    }
    await startMemberSession(found);
  };

  const handleLogout = () => {
    setIsLoggedIn(false);
    setCustomerId("");
    setBasket([]);
    setDecision(null);
    setAppliedOffer(null);
    setOrderComplete(false);
    setBannerMsg("");
    setErrorMsg("");
  };

  const handleSwitchCustomerOrReset = async (nextId = customerId) => {
    const found = customers.find((c) => c.id === nextId);
    if (found) {
      await startMemberSession(found);
    }
  };

  const handleAddItem = async (product) => {
    if (!activeCustomer || busy) return;
    setBusy(true);
    setOrderComplete(false);
    setBannerMsg("");
    setBasket((prev) =>
      prev.find((item) => item.id === product.id)
        ? prev.map((item) =>
            item.id === product.id
              ? { ...item, quantity: item.quantity + 1 }
              : item
          )
        : [...prev, { ...product, quantity: 1 }]
    );

    try {
      await postEvent("BASKET_ITEM_SCANNED", null, product);
      setBannerMsg(`Added ${product.name} to your cart — offers refreshed.`);
    } catch (err) {
      setErrorMsg(err.message);
    }

    await fetchDecisionFor(customerId, storeId, sessionId);
    setBusy(false);
  };

  const handleApplyOffer = async (offer) => {
    setBusy(true);
    try {
      await postEvent("OFFER_CLICKED", offer.offer_id);
      setAppliedOffer(offer);

      const offerCat = (offer.category || "").toUpperCase();
      const offerTitle = (offer.offer_title || "").toLowerCase();
      const matchedProd =
        products.find((p) => (p.category || "").toUpperCase() === offerCat) ||
        products.find((p) => offerTitle.includes((p.name || "").toLowerCase().split(" ")[0]));

      if (matchedProd) {
        setBasket((prev) =>
          prev.find((item) => item.id === matchedProd.id)
            ? prev.map((item) =>
                item.id === matchedProd.id
                  ? { ...item, quantity: item.quantity + 1 }
                  : item
              )
            : [...prev, { ...matchedProd, quantity: 1 }]
        );
        await postEvent("BASKET_ITEM_SCANNED", offer.offer_id, matchedProd);
        await fetchDecisionFor(customerId, storeId, sessionId);
        setBannerMsg(
          `Added ${matchedProd.name} & applied "${offer.offer_title}" (-₹${Number(
            offer.discount_value
          ).toFixed(0)}). Next best offer updated!`
        );
      } else {
        setBannerMsg(
          `Applied "${offer.offer_title}" (-₹${Number(
            offer.discount_value
          ).toFixed(0)}) to your order.`
        );
      }
    } catch (err) {
      setErrorMsg(err.message);
    } finally {
      setBusy(false);
    }
  };

  const handleSaveOffer = async (offer) => {
    setBusy(true);
    try {
      await postEvent("OFFER_SAVED", offer.offer_id);
      setSavedIds((prev) => [...new Set([...prev, offer.offer_id])]);
      setBannerMsg(
        `Saved "${offer.offer_title}" to ${customerId}'s 7Rewards wallet.`
      );
    } catch (err) {
      setErrorMsg(err.message);
    } finally {
      setBusy(false);
    }
  };

  const handleDismissOffer = async (offer) => {
    setBusy(true);
    try {
      await postEvent("OFFER_DISMISSED", offer.offer_id);
      setDismissedIds((prev) => [...new Set([...prev, offer.offer_id])]);
      setBannerMsg("Skipped offer — showing next available store promotion.");
    } catch (err) {
      setErrorMsg(err.message);
    } finally {
      setBusy(false);
    }
  };

  const handleCompleteCheckout = async () => {
    if (basket.length === 0 || busy) return;
    setBusy(true);
    try {
      await postEvent("PURCHASE_COMPLETED", appliedOffer?.offer_id || null);
      setOrderComplete(true);
      setBannerMsg(
        `Order confirmed for ${customerId} at Store ${storeId}!`
      );
    } catch (err) {
      setErrorMsg(err.message);
    } finally {
      setBusy(false);
    }
  };

  const visibleOffers = (decision?.offers || []).filter(
    (o) => !dismissedIds.includes(o.offer_id)
  );
  const topOffer = visibleOffers[0] || null;
  const backupOffers = visibleOffers.slice(1, 3);

  const totalUnits = basket.reduce((sum, item) => sum + item.quantity, 0);
  const subtotal = basket.reduce(
    (sum, item) => sum + item.unitPrice * item.quantity,
    0
  );
  const appliedDiscount = appliedOffer
    ? Math.min(subtotal, Number(appliedOffer.discount_value || 0))
    : 0;
  const totalPayable = Math.max(0, subtotal - appliedDiscount);

  const categories = ["ALL", ...Object.keys(CATEGORY_META)];
  const filteredProducts =
    selectedCategory === "ALL"
      ? products
      : products.filter((p) => p.category === selectedCategory);

  // =========================================================================
  // 1. 7REWARDS MEMBER LOGIN SCREEN
  // =========================================================================
  if (!isLoggedIn) {
    return (
      <div className="min-h-screen bg-[#f4f6f5] text-[#132a20] flex flex-col">
        <div className="grid h-2 w-full grid-cols-3">
          <div className="bg-[#F37021]" />
          <div className="bg-[#006542]" />
          <div className="bg-[#EE2737]" />
        </div>

        <div className="mx-auto flex w-full max-w-4xl flex-1 flex-col items-center justify-center px-6 py-12">
          <div className="w-full max-w-md rounded-3xl border border-slate-200 bg-white p-8 shadow-sm">
            <div className="flex items-center gap-3.5">
              <div className="flex h-14 w-14 items-center justify-center rounded-2xl border-2 border-[#006542] bg-[#fff8f1] shadow-xs">
                <span className="text-4xl font-black tracking-tighter text-[#F37021]">
                  7
                </span>
              </div>
              <div>
                <h1 className="text-xl font-extrabold tracking-tight text-[#004d33]">
                  7Rewards Member Sign-In
                </h1>
                <p className="text-xs text-slate-500">
                  Real-Time Next Best Offer · Personalized In-Store Offers
                </p>
              </div>
            </div>

            {errorMsg && (
              <div className="mt-4 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs font-medium text-rose-800">
                {errorMsg}
              </div>
            )}

            <form onSubmit={handleLoginSubmit} className="mt-6 space-y-4">
              <div>
                <label className="block text-xs font-bold uppercase tracking-wider text-slate-500">
                  7Rewards Member ID
                </label>
                <div className="mt-1.5 flex gap-2">
                  <input
                    type="text"
                    value={loginInput}
                    onChange={(e) => setLoginInput(e.target.value)}
                    placeholder="Enter Member ID"
                    className="w-full rounded-xl border border-slate-300 bg-slate-50 px-3.5 py-2.5 text-sm font-bold text-slate-900 focus:border-[#006542] focus:bg-white focus:outline-none"
                  />
                  <button
                    type="submit"
                    disabled={bootstrapLoading || customers.length === 0}
                    className="inline-flex shrink-0 items-center gap-1.5 rounded-xl bg-[#006542] px-5 py-2.5 text-sm font-extrabold text-white shadow-xs hover:bg-[#004d33] disabled:opacity-50"
                  >
                    <LogIn className="h-4 w-4" />
                    Sign In
                  </button>
                </div>
                {loginError && (
                  <p className="mt-1.5 text-xs font-semibold text-[#EE2737]">
                    {loginError}
                  </p>
                )}
              </div>
            </form>
          </div>
        </div>
      </div>
    );
  }

  // =========================================================================
  // 2. AUTHENTICATED 7REWARDS STOREFRONT & SMART CART
  // =========================================================================
  return (
    <div className="min-h-screen bg-[#f4f6f5] text-[#132a20]">
      <div className="grid h-2 w-full grid-cols-3">
        <div className="bg-[#F37021]" />
        <div className="bg-[#006542]" />
        <div className="bg-[#EE2737]" />
      </div>

      <header className="border-b border-slate-200 bg-white shadow-xs">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-6 py-4">
          <div className="flex items-center gap-3.5">
            <div className="flex h-12 w-12 items-center justify-center rounded-xl border-2 border-[#006542] bg-[#fff8f1] shadow-xs">
              <span className="text-3xl font-black tracking-tighter text-[#F37021]">
                7
              </span>
            </div>
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <h1 className="text-lg font-extrabold tracking-tight text-[#004d33]">
                  7-Eleven 7Rewards Storefront &amp; Smart Cart
                </h1>
                <span className="inline-flex items-center gap-1 rounded-full bg-[#e6f3ee] px-2.5 py-0.5 text-xs font-bold text-[#006542]">
                  <Store className="h-3.5 w-3.5" /> Store {storeId}
                </span>
              </div>
              <p className="mt-0.5 text-xs text-slate-500">
                Welcome back, Member {customerId} · Real-time offers tailored
                as you shop
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <div className="hidden text-right sm:block">
              <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                7Rewards Member
              </div>
              <div className="text-xs font-bold">
                {isOptedOut ? (
                  <span className="inline-flex items-center gap-1 text-[#EE2737]">
                    <ShieldAlert className="h-3.5 w-3.5" /> Promotions Opted Out
                  </span>
                ) : (
                  <span className="inline-flex items-center gap-1 text-[#006542]">
                    <Award className="h-3.5 w-3.5" />{" "}
                    {activeCustomer?.tier || "GOLD"} Tier Active
                  </span>
                )}
              </div>
            </div>

            <select
              value={customerId}
              onChange={(e) => handleSwitchCustomerOrReset(e.target.value)}
              disabled={busy}
              className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-bold text-slate-800 shadow-2xs focus:border-[#006542] focus:outline-none"
            >
              {customers.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.id} · {c.tier} ({c.storeId})
                  {c.optedOut ? " — Opted Out" : ""}
                </option>
              ))}
            </select>

            <button
              type="button"
              onClick={handleLogout}
              className="inline-flex items-center gap-1 rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-bold text-slate-700 hover:bg-rose-50 hover:text-[#EE2737]"
            >
              <LogOut className="h-3.5 w-3.5" />
              Sign Out
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-6 py-6 space-y-6">
        {/* Top KPI Summary Cards */}
        <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-2xs">
            <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
              <span>My Cart Total</span>
              <ShoppingBag className="h-4 w-4 text-[#006542]" />
            </div>
            <div className="mt-2 flex items-baseline gap-2">
              <span className="text-2xl font-extrabold text-slate-900">
                ₹{subtotal.toFixed(0)}
              </span>
              <span className="text-xs font-medium text-slate-500">
                ({totalUnits} items)
              </span>
            </div>
            <div className="mt-1 text-[11px] text-slate-400">
              {appliedDiscount > 0
                ? `Promo applied: -₹${appliedDiscount.toFixed(0)}`
                : "No promo discount applied yet"}
            </div>
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-2xs">
            <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
              <span>Projected Offer Net Margin</span>
              <TrendingUp className="h-4 w-4 text-[#F37021]" />
            </div>
            <div className="mt-2 flex items-baseline gap-2">
              <span className="text-2xl font-extrabold text-slate-900">
                {topOffer && !isOptedOut
                  ? `₹${Number(topOffer.post_discount_margin || 0).toFixed(0)}`
                  : "—"}
              </span>
              {topOffer && !isOptedOut && (
                <span className="rounded bg-emerald-50 px-1.5 py-0.5 text-[11px] font-bold text-[#006542]">
                  Margin Protected
                </span>
              )}
            </div>
            <div className="mt-1 text-[11px] text-slate-400">
              Profit after ₹
              {topOffer && !isOptedOut
                ? Number(topOffer.discount_value || 0).toFixed(0)
                : "0"}{" "}
              customer discount
            </div>
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-2xs">
            <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
              <span>Estimated Redemption Rate</span>
              <BadgePercent className="h-4 w-4 text-[#006542]" />
            </div>
            <div className="mt-2 flex items-baseline gap-2">
              <span className="text-2xl font-extrabold text-[#006542]">
                {topOffer && !isOptedOut
                  ? `${Math.round((topOffer.score || 0) * 100)}%`
                  : "—"}
              </span>
              <span className="text-xs font-medium text-slate-500">
                7-day window
              </span>
            </div>
            <div className="mt-1 text-[11px] text-slate-400">
              {basket.length === 0
                ? "Based on historical Bigtable affinity"
                : "Updated with live basket intent"}
            </div>
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-2xs">
            <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
              <span>Store Offer Policies</span>
              <ShieldCheck className="h-4 w-4 text-[#006542]" />
            </div>
            <div className="mt-2 flex items-baseline gap-2">
              <span className="text-2xl font-extrabold text-slate-900">
                {isOptedOut
                  ? "Opted Out"
                  : decision
                  ? `${decision.suppressed?.length || 0} Excluded`
                  : "Active"}
              </span>
            </div>
            <div className="mt-1 text-[11px] text-slate-400">
              In-stock status, margin &amp; consent checked
            </div>
          </div>
        </section>

        {errorMsg && (
          <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs font-medium text-rose-800">
            {errorMsg}
          </div>
        )}

        {bannerMsg && !errorMsg && (
          <div className="flex items-center justify-between rounded-xl border border-emerald-200 bg-[#e8f5ef] px-4 py-2.5 text-xs font-semibold text-[#005a3b]">
            <span>{bannerMsg}</span>
            <button
              type="button"
              onClick={() => setBannerMsg("")}
              className="text-emerald-700 hover:text-emerald-950"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        )}

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          {/* Left Column: Store Aisles + Smart Cart */}
          <div className="space-y-6 lg:col-span-7">
            <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-2xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <ShoppingCart className="h-5 w-5 text-[#006542]" />
                  <h2 className="text-base font-extrabold text-slate-900">
                    Store {storeId} Aisles — Browse &amp; Add to Cart
                  </h2>
                </div>
                <span className="text-xs text-slate-500">
                  Add items to see live cart offers
                </span>
              </div>

              <div className="mt-4 flex flex-wrap gap-1.5">
                {categories.map((cat) => (
                  <button
                    key={cat}
                    type="button"
                    onClick={() => setSelectedCategory(cat)}
                    className={`rounded-lg px-3 py-1.5 text-xs font-bold transition ${
                      selectedCategory === cat
                        ? "bg-[#006542] text-white shadow-2xs"
                        : "bg-slate-100 text-slate-700 hover:bg-slate-200"
                    }`}
                  >
                    {cat === "ALL" ? "All Store Items" : getCategoryLabel(cat)}
                  </button>
                ))}
              </div>

              <div className="mt-4 grid grid-cols-1 gap-2.5 sm:grid-cols-2">
                {filteredProducts.slice(0, 8).map((prod) => {
                  const meta = CATEGORY_META[prod.category] || {
                    label: prod.category,
                    Icon: Package,
                    pill: "bg-slate-100 text-slate-700 border-slate-200",
                  };
                  const IconComp = meta.Icon;
                  return (
                    <button
                      key={prod.id}
                      type="button"
                      disabled={busy || !customerId}
                      onClick={() => handleAddItem(prod)}
                      className="group flex items-center justify-between rounded-xl border border-slate-200 bg-slate-50/70 p-3 text-left transition hover:border-[#006542] hover:bg-white hover:shadow-xs disabled:opacity-50"
                    >
                      <div className="flex items-center gap-3 min-w-0">
                        <div
                          className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-lg border ${meta.pill}`}
                        >
                          <IconComp className="h-4 w-4" />
                        </div>
                        <div className="truncate">
                          <div className="truncate text-sm font-bold text-slate-900 group-hover:text-[#006542]">
                            {prod.name}
                          </div>
                          <div className="text-xs font-semibold text-slate-500">
                            ₹{Number(prod.unitPrice).toFixed(0)} · {meta.label}
                          </div>
                        </div>
                      </div>
                      <span className="ml-2 shrink-0 rounded-lg bg-[#e6f3ee] px-2.5 py-1.5 text-xs font-extrabold text-[#006542] transition group-hover:bg-[#006542] group-hover:text-white">
                        + Add
                      </span>
                    </button>
                  );
                })}
              </div>
            </section>

            {/* Cart & Checkout */}
            <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-2xs">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <ShoppingBag className="h-5 w-5 text-[#F37021]" />
                  <h2 className="text-base font-extrabold text-slate-900">
                    My Shopping Cart &amp; Checkout
                  </h2>
                </div>
                {basket.length > 0 && (
                  <button
                    type="button"
                    onClick={() => handleSwitchCustomerOrReset(customerId)}
                    className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-semibold text-slate-600 hover:bg-slate-100"
                  >
                    <RefreshCw className="h-3.5 w-3.5" />
                    Clear Cart
                  </button>
                )}
              </div>

              {basket.length === 0 ? (
                <div className="mt-4 rounded-xl border border-dashed border-slate-300 bg-slate-50 p-6 text-center text-xs text-slate-500">
                  Your cart is empty. Browse your personalized starter offers on
                  the right, or add{" "}
                  <strong className="text-slate-700">
                    Crunchy Biscuits Pack (P006)
                  </strong>{" "}
                  above to see live basket re-ranking.
                </div>
              ) : (
                <div className="mt-4 space-y-2.5">
                  {basket.map((item) => (
                    <div
                      key={item.id}
                      className="flex items-center justify-between rounded-xl border border-slate-100 bg-slate-50 px-3.5 py-2.5 text-sm"
                    >
                      <div>
                        <span className="font-bold text-slate-800">
                          {item.name}
                        </span>
                        <span className="ml-2 rounded bg-white px-1.5 py-0.5 text-xs font-semibold text-slate-500">
                          × {item.quantity}
                        </span>
                      </div>
                      <span className="font-bold text-slate-900">
                        ₹{(item.unitPrice * item.quantity).toFixed(0)}
                      </span>
                    </div>
                  ))}

                  <div className="space-y-1.5 border-t border-slate-200 pt-3 text-sm">
                    <div className="flex justify-between text-slate-600">
                      <span>Subtotal</span>
                      <span className="font-semibold">
                        ₹{subtotal.toFixed(0)}
                      </span>
                    </div>
                    {appliedOffer && (
                      <div className="flex justify-between font-bold text-[#006542]">
                        <span>7Rewards Offer ({appliedOffer.offer_title})</span>
                        <span>-₹{appliedDiscount.toFixed(0)}</span>
                      </div>
                    )}
                    <div className="flex justify-between border-t border-dashed border-slate-200 pt-2 text-base font-extrabold text-slate-900">
                      <span>Total Payable</span>
                      <span className="text-[#006542]">
                        ₹{totalPayable.toFixed(0)}
                      </span>
                    </div>
                  </div>

                  <div className="pt-2">
                    {orderComplete ? (
                      <div className="flex items-center justify-between rounded-xl border border-emerald-200 bg-[#e8f5ef] px-4 py-3 text-xs font-bold text-[#006542]">
                        <span className="inline-flex items-center gap-1.5">
                          <UserCheck className="h-4 w-4" />
                          Order Paid &amp; Logged (Session {sessionId})
                        </span>
                        <button
                          type="button"
                          onClick={() =>
                            handleSwitchCustomerOrReset(customerId)
                          }
                          className="rounded-lg bg-[#006542] px-3 py-1.5 text-white hover:bg-[#004d33]"
                        >
                          Start Next Order
                        </button>
                      </div>
                    ) : (
                      <button
                        type="button"
                        disabled={busy}
                        onClick={handleCompleteCheckout}
                        className="w-full rounded-xl bg-[#F37021] py-3 text-sm font-extrabold text-white shadow-xs transition hover:bg-[#d95d14] disabled:opacity-60"
                      >
                        Complete Checkout &amp; Pay ₹{totalPayable.toFixed(0)}
                      </button>
                    )}
                  </div>
                </div>
              )}
            </section>
          </div>

          {/* Right Column: Real-Time NBO & Arbitration Guardrails */}
          <div className="space-y-6 lg:col-span-5">
            <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-2xs">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <Sparkles className="h-5 w-5 text-[#F37021]" />
                  <h2 className="text-base font-extrabold text-slate-900">
                    {basket.length === 0
                      ? "Personalized For You (Starter Offers)"
                      : "Next Best Offer Recommendation"}
                  </h2>
                </div>
              </div>

              {isOptedOut ? (
                <div className="mt-4 rounded-2xl border border-rose-200 bg-rose-50 p-6">
                  <div className="flex items-center gap-2 text-sm font-extrabold text-[#EE2737]">
                    <ShieldAlert className="h-5 w-5" /> Personalized Offers
                    Disabled
                  </div>
                  <p className="mt-2 text-xs leading-relaxed text-slate-700">
                    Member <strong>{customerId}</strong> has opted out of
                    personalized marketing promotions. Shopping and checkout
                    continue normally without displaying targeted offers.
                  </p>
                </div>
              ) : offerStatus === "loading" ? (
                <div className="mt-4 rounded-2xl border border-slate-200 bg-slate-50 p-8 text-center text-xs font-semibold text-slate-600">
                  Checking eligible store promotions...
                </div>
              ) : topOffer ? (
                <div className="mt-4 space-y-4">
                  <div className="overflow-hidden rounded-2xl border-2 border-[#006542] bg-[#f3faf6] shadow-sm">
                    <div className="flex items-center justify-between bg-[#006542] px-4 py-2 text-white">
                      <span className="text-xs font-extrabold uppercase tracking-wider">
                        #1 Recommended Upsell
                      </span>
                      <span className="rounded-full bg-white/20 px-2.5 py-0.5 text-xs font-bold">
                        {Math.round((topOffer.score || 0) * 100)}% Likely to
                        Redeem
                      </span>
                    </div>

                    <div className="p-5">
                      <div className="inline-flex items-center gap-1 rounded-lg bg-[#F37021] px-2.5 py-1 text-xs font-extrabold text-white">
                        SAVE ₹{Number(topOffer.discount_value || 0).toFixed(0)}{" "}
                        INSTANTLY
                      </div>

                      <h3 className="mt-3 text-xl font-extrabold text-slate-900">
                        {topOffer.offer_title}
                      </h3>

                      <p className="mt-1 text-xs text-slate-600">
                        Department:{" "}
                        <strong>{getCategoryLabel(topOffer.category)}</strong> ·
                        Promo #{topOffer.offer_id}
                        {topOffer.bundle_flag === 1 && (
                          <span className="ml-2 rounded bg-amber-200 px-1.5 py-0.5 text-[10px] font-extrabold text-amber-950">
                            COMBO BUNDLE
                          </span>
                        )}
                      </p>

                      <div className="mt-4 grid grid-cols-2 gap-2 rounded-xl border border-emerald-200 bg-white p-3 text-xs">
                        <div>
                          <div className="text-slate-400">
                            Customer Discount
                          </div>
                          <div className="font-extrabold text-[#F37021]">
                            ₹{Number(topOffer.discount_value || 0).toFixed(0)}{" "}
                            Off
                          </div>
                        </div>
                        <div>
                          <div className="text-slate-400">Store Net Margin</div>
                          <div className="font-extrabold text-[#006542]">
                            +₹
                            {Number(topOffer.post_discount_margin || 0).toFixed(
                              0
                            )}{" "}
                            Profit
                          </div>
                        </div>
                      </div>

                      <div className="mt-5 flex gap-2">
                        <button
                          type="button"
                          disabled={
                            busy || appliedOffer?.offer_id === topOffer.offer_id
                          }
                          onClick={() => handleApplyOffer(topOffer)}
                          className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-xl bg-[#006542] py-2.5 text-xs font-extrabold text-white shadow-xs hover:bg-[#004d33] disabled:opacity-60"
                        >
                          <CheckCircle2 className="h-4 w-4" />
                          {appliedOffer?.offer_id === topOffer.offer_id
                            ? "Applied to Bill"
                            : "Apply to Bill"}
                        </button>
                        <button
                          type="button"
                          disabled={
                            busy || savedIds.includes(topOffer.offer_id)
                          }
                          onClick={() => handleSaveOffer(topOffer)}
                          className="inline-flex items-center gap-1 rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-xs font-bold text-slate-700 hover:bg-slate-50 disabled:opacity-60"
                        >
                          <Bookmark className="h-3.5 w-3.5" />
                          {savedIds.includes(topOffer.offer_id)
                            ? "Saved"
                            : "Save"}
                        </button>
                        <button
                          type="button"
                          disabled={busy}
                          onClick={() => handleDismissOffer(topOffer)}
                          className="inline-flex items-center gap-1 rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-xs font-bold text-slate-600 hover:bg-rose-50 hover:text-[#EE2737] disabled:opacity-60"
                        >
                          Skip
                        </button>
                      </div>
                    </div>
                  </div>

                  {backupOffers.length > 0 && (
                    <div className="space-y-2">
                      <div className="text-[11px] font-bold uppercase tracking-wider text-slate-400">
                        Backup Merchandising Offers
                      </div>
                      {backupOffers.map((offer, idx) => (
                        <div
                          key={offer.offer_id}
                          className="flex items-center justify-between rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5"
                        >
                          <div>
                            <div className="text-xs font-extrabold text-slate-800">
                              #{idx + 2} · {offer.offer_title}
                            </div>
                            <div className="text-[11px] text-slate-500">
                              Save ₹
                              {Number(offer.discount_value || 0).toFixed(0)} ·
                              Net Margin ₹
                              {Number(offer.post_discount_margin || 0).toFixed(
                                0
                              )}
                            </div>
                          </div>
                          <span className="rounded-lg bg-white px-2 py-1 text-xs font-bold text-[#006542] ring-1 ring-slate-200">
                            {Math.round((offer.score || 0) * 100)}%
                          </span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              ) : (
                <div className="mt-4 rounded-2xl border border-slate-200 bg-slate-50 p-6 text-center text-xs text-slate-600">
                  No additional eligible promotions available for this basket.
                </div>
              )}
            </section>

            {/* Excluded Promotions Audit Panel */}
            {decision && (decision.suppressed?.length || 0) > 0 && (
              <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-2xs">
                <div className="flex items-center gap-2">
                  <ShieldCheck className="h-4 w-4 text-[#006542]" />
                  <h2 className="text-xs font-extrabold uppercase tracking-wider text-slate-700">
                    Excluded Promotions ({decision.suppressed.length})
                  </h2>
                </div>
                <p className="mt-1 text-[11px] text-slate-500">
                  Offers automatically held back based on store stock, margin
                  rules, and current basket items:
                </p>
                <div className="mt-3 space-y-1.5">
                  {decision.suppressed.map((sup, idx) => (
                    <div
                      key={idx}
                      className="flex items-center justify-between rounded-lg bg-slate-50 px-3 py-2 text-xs"
                    >
                      <span className="font-bold text-slate-800">
                        {sup.offer_title || getCategoryLabel(sup.category)}
                      </span>
                      <span className="font-medium text-slate-600">
                        {SUPPRESSION_LABELS[sup.reason] || sup.reason}
                      </span>
                    </div>
                  ))}
                </div>
              </section>
            )}
          </div>
        </div>
      </main>
    </div>
  );
}
