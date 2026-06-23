# -*- coding: utf-8 -*-
"""Conversation analytics service."""
import re
import uuid
from collections import Counter
from datetime import datetime, timedelta
from typing import Dict, List, Tuple

from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.models.work_history import WorkHistoryItem
from app.models.qa_history import QAHistory


STOPWORDS = set((
    'a an the of to in on for and or but if then so is am are be been being '
    'do does did done have has had having i you he she it we they me him her '
    'us them my your his its our their this that these those what which who '
    'whom whose not no nor as at by from with about into over under after '
    'before between during through above below up down out off again further '
    'here there when where why how all any both each few more most other some '
    'such only own same than too very can will just should now please help '
    'thanks hi hello ok yes'.split()
))


def _tokenize(text):
    if not text:
        return []
    toks = re.findall(r'[A-Za-z0-9_]+|[\u4e00-\u9fff]', text.lower())
    return [t for t in toks if t not in STOPWORDS and len(t) > 1]


def _jaccard(a, b):
    sa, sb = set(a), set(b)
    if not sa or not sb:
        return 0.0
    inter = sa and sb
    return len(inter) / len(sa or sb)


def _canonical_question(question):
    toks = _tokenize(question)
    if not toks:
        return (question or '')[:40] or '(empty)'
    freq = Counter(toks)
    top = [w for w, _ in freq.most_common(4)]
    return ' / '.join(top) if top else (question or '')[:40]


def cluster_recent_questions(
    db,
    lookback_days=30,
    min_cluster_size=3,
    similarity_threshold=0.45,
    max_rows=2000,
):
    cutoff = datetime.utcnow() - timedelta(days=lookback_days)
    rows = (db.query(WorkHistoryItem)
              .filter(WorkHistoryItem.created_at >= cutoff)
              .filter(WorkHistoryItem.question.isnot(None))
              .filter(WorkHistoryItem.question != '')
              .order_by(desc(WorkHistoryItem.created_at))
              .limit(max_rows).all())

    items = []
    for r in rows:
        toks = _tokenize(r.question or '')
        if toks:
            items.append((r, toks))

    clusters = []
    for i, (_, toks) in enumerate(items):
        best = -1
        best_sim = 0.0
        for ci, c in enumerate(clusters):
            sim = _jaccard(toks, items[c[0]][1])
            if sim > best_sim:
                best_sim = sim
                best = ci
        if best >= 0 and best_sim >= similarity_threshold:
            clusters[best].append(i)
        else:
            clusters.append([i])

    now = datetime.utcnow()
    out = []
    for c in clusters:
        if len(c) < min_cluster_size:
            continue
        rows_in = [items[i][0] for i in c]
        owners = {str(getattr(r, 'owner_id', '')) for r in rows_in}
        owners.discard('')
        last_at = max((r.created_at for r in rows_in if r.created_at), default=now)
        recency_days = max(1, (now - last_at).days)
        recency_w = 1.0 / (1.0 + 0.1 * recency_days)
        score = len(c) * (1.0 + 0.5 * len(owners)) * recency_w

        seen_q = set()
        sample_q = []
        for r in sorted(rows_in, key=lambda r: r.created_at or now, reverse=True):
            q = (r.question or '').strip()
            if not q or q in seen_q:
                continue
            seen_q.add(q)
            sample_q.append(q[:200])
            if len(sample_q) >= 5:
                break

        sample_a = []
        for r in rows_in[:3]:
            a = (r.answer or '').strip()
            if a:
                sample_a.append(a[:300])

        out.append({
            'id': str(uuid.uuid5(uuid.NAMESPACE_DNS, '|'.join(sample_q[:2]))),
            'label': _canonical_question(sample_q[0] if sample_q else ''),
            'size': len(c),
            'unique_users': len(owners),
            'last_activity': last_at.isoformat() if last_at else None,
            'score': round(score, 3),
            'sample_questions': sample_q,
            'sample_answers': sample_a,
        })

    out.sort(key=lambda x: x['score'], reverse=True)
    return out


def get_cluster_conversations(db, label, lookback_days=30, max_rows=200):
    cutoff = datetime.utcnow() - timedelta(days=lookback_days)
    label_tokens = set(label.replace(' / ', ' ').split())
    if not label_tokens:
        return []

    rows = (db.query(WorkHistoryItem)
              .filter(WorkHistoryItem.created_at >= cutoff)
              .order_by(desc(WorkHistoryItem.created_at))
              .limit(max_rows).all())

    matched = []
    for r in rows:
        rtoks = set(_tokenize(r.question or ''))
        if rtoks and label_tokens and len(rtoks and label_tokens) >= max(1, len(label_tokens) // 2):
            matched.append({
                'id': str(r.id),
                'owner_id': str(r.owner_id),
                'question': r.question or '',
                'answer': r.answer or '',
                'created_at': r.created_at.isoformat() if r.created_at else None,
            })
    return matched


def overview(db, lookback_days=30):
    cutoff = datetime.utcnow() - timedelta(days=lookback_days)
    work_total = db.query(WorkHistoryItem).filter(WorkHistoryItem.created_at >= cutoff).count()
    work_users = db.query(WorkHistoryItem.owner_id).filter(WorkHistoryItem.created_at >= cutoff).distinct().count()
    qa_total = db.query(QAHistory).filter(QAHistory.created_at >= cutoff).count()
    qa_users = db.query(QAHistory.user_id).filter(QAHistory.created_at >= cutoff).distinct().count()
    return {
        'lookback_days': lookback_days,
        'work_dispatches': work_total,
        'work_active_users': work_users,
        'qa_questions': qa_total,
        'qa_active_users': qa_users,
    }
