from dataclasses import dataclass,field
from datetime import datetime
from typing import Any
@dataclass(frozen=True)
class Candidate:
 offer_id:str; product_id:str; category:str; base_score:float; attributes:dict[str,Any]=field(default_factory=dict)
@dataclass(frozen=True)
class DecisionContext:
 request_id:str; customer_id:str; session_id:str; store_id:str; event_time:datetime; max_offers:int=1
@dataclass(frozen=True)
class RuleResult:
 allowed:bool; reason_code:str|None=None
@dataclass(frozen=True)
class ScoredOffer:
 offer_id:str; score:float; rank:int; reason_code:str
@dataclass(frozen=True)
class Decision:
 request_id:str; customer_id:str; selected:tuple[ScoredOffer,...]; suppressed:tuple[tuple[str,str],...]; model_name:str; model_version:str; feature_version:str; mode:str
