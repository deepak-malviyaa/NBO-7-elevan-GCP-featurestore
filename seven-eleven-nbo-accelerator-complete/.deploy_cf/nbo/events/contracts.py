from datetime import datetime
from pydantic import BaseModel
from typing import Literal
class RetailEventV1(BaseModel):
 event_id:str;event_version:Literal['1.0']='1.0';event_type:Literal['STORE_CHECK_IN','PRODUCT_VIEWED','BASKET_ITEM_SCANNED','BASKET_ITEM_REMOVED','OFFER_DISPLAYED','OFFER_CLICKED','OFFER_DISMISSED','OFFER_SAVED','OFFER_REDEEMED','PURCHASE_COMPLETED'];event_time:datetime;customer_id:str;session_id:str;store_id:str;product_id:str|None=None;offer_id:str|None=None;category:str|None=None;quantity:int=0;unit_price:float=0
