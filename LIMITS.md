# Limits, stated plainly

## The data
- Everything is synthetic, so results say nothing about real insurance performance.
- Loss ratio is claims divided by gross premium. A real one would use earned premium and
  allow for reserves that develop over years.
- Exchange rates are invented, one per year.
- The quality checks were written knowing which problems were planted. Real data will have
  problems they do not look for.
- Held-back rows make some totals lower than the true figure. PDF reports use the partner's
  complete figures, so a report can differ from the database for that quarter.

## The assistant
- It can be wrong. A query can be valid SQL and still answer the wrong question. Read the SQL.
- The model's wording of a result is not checked number by number. The result table is shown
  beside it so a person can compare.
- A cited file is checked to be one that was retrieved. Whether it supports the sentence is not.
- Questions are routed by keywords. Unusual wording can reach the wrong tool, and a request
  for a decision phrased in a new way might not be recognised as one.
- Retrieval is keyword based (BM25), so it misses synonyms.

## The evaluation
- The same author wrote the system and the 45 questions, so scores are likely optimistic.
- One bug was found by the evaluation and fixed (a question about 2027 returned the total for
  all years). The scores shown are after that fix.
- No language model has been scored yet.

## Not built
- No login or user permissions. Run it locally only.
- The audit log is a plain file that anyone with access to the machine can edit.
