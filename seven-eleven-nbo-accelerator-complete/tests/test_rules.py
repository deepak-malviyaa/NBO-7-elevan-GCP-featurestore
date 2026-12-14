from datetime import datetime
from nbo.application.rules import InventoryRule,BasketRule
from nbo.domain.models import Candidate,DecisionContext
def test_rules():
 c=Candidate('o','p','COFFEE',.8,{});ctx=DecisionContext('r','c','s','st',datetime.utcnow());assert not InventoryRule().evaluate(ctx,c,{'inventory':{'p':0}}).allowed;assert not BasketRule().evaluate(ctx,c,{'basket_has_coffee':1}).allowed
