from nbo.domain.models import RuleResult
class ConsentRule:
 name='consent'
 def evaluate(self,ctx,c,f):
  ok=bool(f.get('marketing_consent',False));return RuleResult(ok,None if ok else 'NO_CONSENT')
class CampaignValidityRule:
 name='campaign_validity'
 def evaluate(self,ctx,c,f):
  ok=bool(c.attributes.get('campaign_active',True));return RuleResult(ok,None if ok else 'CAMPAIGN_INACTIVE')
class InventoryRule:
 name='inventory'
 def evaluate(self,ctx,c,f):
  q=f.get('inventory',{}).get(c.product_id,0);return RuleResult(q>0,None if q>0 else 'OUT_OF_STOCK')
class MarginRule:
 name='margin'
 def evaluate(self,ctx,c,f):
  ok=float(c.attributes.get('post_discount_margin',0))>=float(c.attributes.get('minimum_margin',0));return RuleResult(ok,None if ok else 'MARGIN_BELOW_FLOOR')
class FrequencyCapRule:
 name='frequency_cap'
 def evaluate(self,ctx,c,f):
  seen=f.get('impressions_7d',{}).get(c.offer_id,0);cap=int(c.attributes.get('frequency_cap_7d',3));return RuleResult(seen<cap,None if seen<cap else 'FREQUENCY_CAP')
class BasketRule:
    def evaluate(self, ctx, candidate, features) -> RuleResult:
        basket_cats = {
            str(c).strip().upper()
            for c in features.get("basket_categories", [])
            if str(c).strip()
        }
        if int(features.get("basket_has_coffee", 0)) == 1:
            basket_cats.add("COFFEE")
        if str(candidate.category).strip().upper() in basket_cats:
            return RuleResult(False, "ITEM_ALREADY_IN_BASKET")
        return RuleResult(True, "OK")
