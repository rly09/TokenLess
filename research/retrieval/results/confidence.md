# Can the engine tell that a document has no answer?

Development questions: 37 answerable, 36 unanswerable (30 of them new and close to the topic of the document). Budget 2,000. No test question was used.

| Method | Old unanswerable, warned | New unanswerable, warned | Answerable, warned |
|---|---|---|---|
| bm25 | 4/6 | 14/30 | 4/37 |
| semantic | 6/6 | 24/30 | 5/37 |
| hybrid | 6/6 | 19/30 | 4/37 |

| Signal | Separation (0.5 = chance, 1 = perfect) |
|---|---|
| Term coverage, bm25 | 0.77 |
| Term coverage, semantic | 0.87 |
| Term coverage, hybrid | 0.81 |
| Cosine of the best chunk | 0.77 |
