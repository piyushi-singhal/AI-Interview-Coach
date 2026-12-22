"""Named SQL analytics queries (Spec §8.6). All user-facing queries take `:user_id`.

The spec names this module `analytics.sql.py`; that is not an importable Python module
name, so it lives here as `analytics_sql.py` (see docs/DECISIONS.md ADR-021).
"""

from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

SCORE_TREND = """
SELECT s.id AS session_id,
       s.role,
       s.interview_type,
       s.ended_at,
       r.overall_score,
       r.overall_score - LAG(r.overall_score) OVER (ORDER BY s.ended_at) AS delta_vs_previous
FROM sessions s
JOIN reports r ON r.session_id = s.id
WHERE s.user_id = :user_id
ORDER BY s.ended_at
"""

CATEGORY_TREND = """
SELECT date_trunc('month', s.ended_at AT TIME ZONE 'UTC') AS month,
       kv.key AS category,
       round(avg((kv.value)::numeric), 2) AS avg_score,
       count(*) AS n_sessions
FROM sessions s
JOIN reports r ON r.session_id = s.id,
     LATERAL jsonb_each_text(r.category_scores) AS kv
WHERE s.user_id = :user_id
GROUP BY 1, 2
ORDER BY 1, 2
"""

WEAKEST_COMPETENCIES = """
WITH final_eval AS (
    SELECT DISTINCT ON (e.question_id)
           e.question_id, e.session_id, e.score
    FROM evaluations e
    JOIN sessions s ON s.id = e.session_id
    WHERE s.user_id = :user_id
    ORDER BY e.question_id, e.created_at DESC
)
SELECT q.competency,
       q.category,
       round(avg(f.score), 2) AS avg_score,
       count(*) AS n_questions
FROM final_eval f
JOIN questions q ON q.id = f.question_id
GROUP BY q.competency, q.category
HAVING count(*) >= 2
ORDER BY avg_score ASC
LIMIT 10
"""

REPEATED_GAPS = """
SELECT lower(g.gap) AS gap, count(*) AS occurrences
FROM evaluations e
JOIN sessions s ON s.id = e.session_id,
     LATERAL jsonb_array_elements_text(e.gaps) AS g(gap)
WHERE s.user_id = :user_id
GROUP BY 1
HAVING count(*) >= 2
ORDER BY occurrences DESC
LIMIT 10
"""

FOLLOW_UP_STATS = """
SELECT s.id AS session_id,
       count(*) FILTER (WHERE t.is_follow_up) AS follow_ups,
       count(*) FILTER (WHERE NOT t.is_follow_up AND t.message_type <> 'closing') AS primary_questions,
       round(count(*) FILTER (WHERE t.is_follow_up)::numeric
             / NULLIF(count(*) FILTER (WHERE NOT t.is_follow_up AND t.message_type <> 'closing'), 0), 2) AS follow_up_ratio
FROM sessions s
JOIN turns t ON t.session_id = s.id
WHERE s.user_id = :user_id
GROUP BY s.id
"""

LLM_LATENCY = """
SELECT purpose,
       count(*) AS calls,
       percentile_cont(0.5)  WITHIN GROUP (ORDER BY latency_ms) AS p50_ms,
       percentile_cont(0.95) WITHIN GROUP (ORDER BY latency_ms) AS p95_ms,
       round(100.0 * avg(schema_valid_first_try::int), 1)       AS schema_valid_first_try_pct
FROM llm_calls
WHERE created_at > now() - interval '7 days' AND status = 'ok'
GROUP BY purpose
ORDER BY purpose
"""

PROMPT_VARIANT_COMPARISON = """
SELECT r.evaluator_variant,
       r.dataset_version,
       r.provider,
       r.model,
       (r.metrics->>'evaluation_agreement_tolerant')::numeric AS agreement,
       (r.metrics->>'unsupported_claim_rate')::numeric        AS unsupported_rate,
       (r.metrics->>'schema_validity_first_pass')::numeric    AS schema_valid,
       r.run_at
FROM evaluation_runs r
ORDER BY r.run_at DESC
LIMIT 20
"""


def _jsonable(value: Any) -> Any:
    if hasattr(value, "isoformat"):
        return value.isoformat()
    if isinstance(value, UUID):
        return str(value)
    if value is not None and type(value).__name__ == "Decimal":
        return float(value)
    return value


async def run_query(db: AsyncSession, sql: str, **params: Any) -> list[dict[str, Any]]:
    result = await db.execute(text(sql), params)
    return [{k: _jsonable(v) for k, v in row.items()} for row in result.mappings().all()]
