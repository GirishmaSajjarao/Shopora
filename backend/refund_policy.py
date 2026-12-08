"""Hybrid, local retrieval over approved Shopora policy clauses.

Semantic vectors use a co-occurrence corpus of policy clauses and paraphrases.
Keyword matching remains independent, and metadata filters run before ranking.
"""
from collections import Counter
from math import log, sqrt

from retrieval import normalize, terms

CLAUSES = (
    ('delivery', (), (), 'Only delivered orders within 30 days are eligible for a damage, defect or wrong-item return.',
     ('package already arrived receipt delivered', 'parcel in transit still travelling unavailable return')),
    ('change', ('change_of_mind',), (), 'Change-of-mind returns close 14 days after delivery.',
     ('buyers remorse regret changed mind unwanted', 'fourteen days cooling off no longer needed')),
    ('grocery_window', ('damaged','defective','wrong_item','missing_item'), ('Grocery',),
     'Grocery fault returns close seven days after delivery.', ('expired fresh food seven days grocery',)),
    ('condition', ('change_of_mind',), (), 'Opened items require staff review for change-of-mind requests.',
     ('broken seal opened package product condition',)),
    ('restricted', ('change_of_mind',), ('Beauty','Grocery'), 'Beauty and Grocery require staff review for change-of-mind requests.',
     ('makeup cosmetics skin care food groceries perishable exception', 'restricted department discretionary return')),
    ('evidence', ('damaged','defective','wrong_item'), (), 'Attach up to three private JPEG, PNG or WebP photos of at most 1 MiB each when support needs evidence.',
     ('cracked shattered broken product proof photograph', 'incorrect damaged faulty upload pictures additional information')),
    ('shipping', (), (), 'Express shipping is refundable only for a single eligible full-order fault refund.',
     ('postage freight courier delivery charge transport cost', 'shipping fee full basket defective merchandise')),
    ('amount', (), (), 'The quote uses purchase-time line and order discounts, applicable tax, quantities, and the outstanding simulated balance.',
     ('coupon voucher promotional markdown sales tax vat allocation', 'how much money price exact outstanding amount')),
    ('approval', (), (), 'Only an administrator can approve the exact proposal. A pending proposal does not move money.',
     ('awaiting authorization human review permission staff decision', 'processing pending approved rejected status')),
    ('cancellation', ('cancel_order',), (), 'Before dispatch, an administrator-approved cancellation refunds the complete simulated charge including shipping.',
     ('cancel before shipping withdraw pending order',)),
    ('replacement', ('damaged','defective','wrong_item'), (), 'Replacement is subject to the same eligibility and available stock. Tracking and fulfillment are simulated.',
     ('exchange swap substitute damaged wrong defective product', 'replacement shipment tracking logistics fulfillment')),
    ('duplicate', (), (), 'Previously refunded or replaced quantities cannot be refunded again. Simulated refund receipts have unique transaction IDs.',
     ('already reimbursed twice duplicate payment refund balance', 'remaining quantity previous partial reimbursement')),
)


def words(text):
    return terms(normalize(text))


DOCUMENTS=[Counter(words(row[3])) for row in CLAUSES]
DF=Counter(word for vector in DOCUMENTS for word in vector)
# Soft concept membership is learned from term incidence within curated policy examples.
# Second-order overlap allows paraphrases with no direct keyword hit to rank.
CONTEXTS=[set(words(' '.join((row[3],*row[4])))) for row in CLAUSES]


def semantic_vector(tokens):
    return [sum(tokens[word] for word in tokens.keys() & context) / sqrt(len(context)) for context in CONTEXTS]


SEMANTIC=[semantic_vector(Counter({word:1 for word in context})) for context in CONTEXTS]


def cosine(a,b):
    norm=sqrt(sum(x*x for x in a)*sum(x*x for x in b))
    return sum(x*y for x,y in zip(a,b))/norm if norm else 0


def retrieve_policy(query, version, reason=None, category=None, limit=4):
    tokens=Counter(words(query))
    query_embedding=semantic_vector(tokens)
    candidates=[]
    for clause, document, embedding in zip(CLAUSES,DOCUMENTS,SEMANTIC):
        code,reasons,categories,text,_=clause
        if (reason and reasons and reason not in reasons) or (categories and category not in categories):
            continue
        keyword=sum(log(1+(len(CLAUSES)-DF[word]+.5)/(DF[word]+.5))
                    *document[word]*2.2/(document[word]+1.2)
                    for word in tokens.keys() & document.keys())
        semantic=cosine(query_embedding,embedding)
        score=.55*keyword/(1+keyword)+.45*semantic
        if score>0:
            candidates.append((score,code,text,keyword,semantic))
    candidates.sort(key=lambda row:(-row[0],row[1]))
    return [{'citation':f'{version}#{code}','text':text,'keyword_score':round(keyword,3),
             'semantic_score':round(semantic,3)} for _,code,text,keyword,semantic in candidates[:limit]]
