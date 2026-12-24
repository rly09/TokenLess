# Reference answer review, in batches

The same 51 answers as in [reference_review.md](reference_review.md), with the source passages and the open points. Record of decisions: [reference_review.csv](reference_review.csv).

- Page numbers count from the start of the PDF file. They can differ from the printed numbers.
- The passages are from the raw text of the PDF, with words joined that were split at a line end. "…" replaces dot leaders.
- "Uncertainty" is written by the author of the drafts, who is an AI model. It can miss a problem, so open the PDF.
- The questions are frozen. Only the reference answers can change.
- This page shows version 1 of the answers, as they were reviewed. What changed afterwards is in [review_report.md](review_report.md).

Decisions: **accept**, **correct** (say what must change) or **reject** (the answer is wrong or cannot be settled).

| Section | Answers |
|---|---|
| Batches 1 to 3: random sample | 30 |
| Four answers with a decision for you | 4 |
| Other flagged answers | 17 |

## Batch 1 of 3: random sample, 1 to 10

### 1. PMC1314914-02

**Question:** What was the highest maximum soil arsenic concentration on a property?

**Draft answer:** 1,124 mg/kg.

**Required for a correct answer:**

- The maximum is 1,124 mg/kg

**Conditions and details:**

- The same property had the highest average, 340 mg/kg

**Source passages:**

> The highest maximum (1,124 mg/kg) and average (340 mg/kg) sample values were from the same property.
>
> — [p. 3](../../../.cache/corpus/evaluation/PMC1314914.pdf#page=3)

> Range 4.6–340 6.2–1,124
>
> — [p. 4](../../../.cache/corpus/evaluation/PMC1314914.pdf#page=4)

**PDF pages of the reference:** [p. 3](../../../.cache/corpus/evaluation/PMC1314914.pdf#page=3), [p. 4](../../../.cache/corpus/evaluation/PMC1314914.pdf#page=4)

**Uncertainty:** The question does not name a site. Table 6 on page 5 lists soil up to 2,069 mg/kg near the Ruston/North Tacoma smelter, from an older study elsewhere. The draft reads the question as the paper's own study in Middleport.

### 2. PMC1314914-03

**Question:** Which staple food went along with more arsenic in the participants' urine?

**Draft answer:** Rice or rice products.

**Required for a correct answer:**

- Rice or rice products

**Conditions and details:**

- 4.5 against 3.7 µg/L (geometric means, p = 0.003)

**Source passages:**

> were higher for those who ate rice or rice products [GM (n) = 4.5 µg/L (127) vs. 3.7 µg/L (308); p = 0.003]
>
> — [p. 4](../../../.cache/corpus/evaluation/PMC1314914.pdf#page=4)

**PDF pages of the reference:** [p. 4](../../../.cache/corpus/evaluation/PMC1314914.pdf#page=4)

**Uncertainty:** This is an association among all participants, not only children. The paper does not prove a cause; page 5 says that rice "may increase" exposure.

### 3. PMC1314914-04

**Question:** What was the urinary arsenic of children living less than 0.5 miles from the Ruston/North Tacoma smelter in 1985-1986?

**Draft answer:** 52.1 µg/L on average (standard deviation 42.5), an arithmetic average of 118 children.

**Required for a correct answer:**

- The average is 52.1 µg/L

**Conditions and details:**

- It is an arithmetic average, not a geometric mean
- Speciated urinary arsenic

**Source passages:**

> < 0.5 miles from smelter 118 52.1 (42.5)b NR
>
> — [p. 5](../../../.cache/corpus/evaluation/PMC1314914.pdf#page=5)

> bArithmetic averages were reported for urine and soil.
>
> — [p. 5](../../../.cache/corpus/evaluation/PMC1314914.pdf#page=5)

**PDF pages of the reference:** [p. 5](../../../.cache/corpus/evaluation/PMC1314914.pdf#page=5)

**Uncertainty:** The column is headed GM (GSD), but footnote b says these values are arithmetic averages. The draft calls 42.5 a standard deviation; the footnote does not say so in words. The same table has 16.2 µg/L for 1987, which is the wrong year.

### 4. PMC13553206-01

**Question:** How did the Kilbrandon Commission define devolution?

**Draft answer:** As the delegation of central government powers without the relinquishment of sovereignty.

**Required for a correct answer:**

- Delegation of central government powers
- Without giving up sovereignty

**Source passages:**

> the Kilbrandon Commission defined devolution as ‘the delegation of central government powers without the relinquishment of sovereignty’
>
> — [p. 4](../../../.cache/corpus/evaluation/PMC13553206.pdf#page=4)

**PDF pages of the reference:** [p. 4](../../../.cache/corpus/evaluation/PMC13553206.pdf#page=4)

**Uncertainty:** None in the definition. Page 4 also has a different definition by Bradley and Ewing, which must not be accepted.

### 5. PMC13553206-02

**Question:** Which former possessions besides the UK have no written constitution?

**Draft answer:** New Zealand and Israel.

**Required for a correct answer:**

- New Zealand
- Israel

**Source passages:**

> Besides the UK, only two former possessions (New Zealand and Israel) do not have a written constitution.
>
> — [p. 20](../../../.cache/corpus/evaluation/PMC13553206.pdf#page=20)

**PDF pages of the reference:** [p. 20](../../../.cache/corpus/evaluation/PMC13553206.pdf#page=20)

**Uncertainty:** None found.

### 6. PMC13553206-04

**Question:** If a Channel Island attacked France, who would be answerable under international law?

**Draft answer:** The United Kingdom. The example in the text is an attack by the government of Sark, which would be an act of the UK.

**Required for a correct answer:**

- The United Kingdom

**Conditions and details:**

- The UK is responsible for the Crown Dependencies

**Source passages:**

> The UK is responsible for devolved nations, the Crown Dependencies and the British Overseas Territories. If the government of Sark launched an armed attack on France, that would be an act of the UK.
>
> — [p. 14](../../../.cache/corpus/evaluation/PMC13553206.pdf#page=14)

**PDF pages of the reference:** [p. 14](../../../.cache/corpus/evaluation/PMC13553206.pdf#page=14)

**Uncertainty:** The text names Sark, not "a Channel Island", so the question needs one small step. Page 16 confirms that the Channel Islands are Crown Dependencies.

### 7. PMC13553206-05

**Question:** When does the Crown divide according to Anne Twomey?

**Draft answer:** When ministers of a particular territory acquire the right to give separate advice to the monarch.

**Required for a correct answer:**

- When ministers of a territory acquire the right to give separate advice to the monarch

**Source passages:**

> Anne Twomey argues that, when ministers of a particular territory acquire the right to render separate advice to the monarch, the Crown divides.
>
> — [p. 27](../../../.cache/corpus/evaluation/PMC13553206.pdf#page=27)

**PDF pages of the reference:** [p. 27](../../../.cache/corpus/evaluation/PMC13553206.pdf#page=27)

**Uncertainty:** The article reports Twomey's view and then questions it. The draft gives only the view, as the question asks.

### 8. PMC13553206-06

**Question:** Which principle says choices should be taken near the people they concern?

**Draft answer:** Subsidiarity.

**Required for a correct answer:**

- Subsidiarity

**Conditions and details:**

- The decision makers are accountable to the people affected

**Source passages:**

> Subsidiarity is a principle of justice. It demands that decisions be made as close as possible to the people who are affected by them, by decision makers who are accountable to those people.
>
> — [p. 5](../../../.cache/corpus/evaluation/PMC13553206.pdf#page=5)

**PDF pages of the reference:** [p. 5](../../../.cache/corpus/evaluation/PMC13553206.pdf#page=5)

**Uncertainty:** None found.

### 9. PMC6945217-03

**Question:** What was the fine for refusing vaccination in Massachusetts?

**Draft answer:** $5.

**Required for a correct answer:**

- The fine was $5

**Source passages:**

> Massachusetts vaccination law also penalised vaccination refusal with a $5 fine.
>
> — [p. 26](../../../.cache/corpus/evaluation/PMC6945217.pdf#page=26)

**PDF pages of the reference:** [p. 26](../../../.cache/corpus/evaluation/PMC6945217.pdf#page=26)

**Uncertainty:** None found. It is the only fine in the article.

### 10. PMC6945217-05

**Question:** Which vaccination strategy used in Liverpool was later adopted by the World Health Organisation?

**Draft answer:** Selective ring vaccination of the contacts living near cases.

**Required for a correct answer:**

- Selective ring vaccination of contacts

**Conditions and details:**

- It was used in the smallpox eradication campaign of the 1970s

**Source passages:**

> This strategy of selective ring vaccination of contacts living proximate to cases which was used in Liverpool was adopted during the World Health Organisation smallpox eradication campaign of the 1970s.
>
> — [p. 28](../../../.cache/corpus/evaluation/PMC6945217.pdf#page=28)

**PDF pages of the reference:** [p. 28](../../../.cache/corpus/evaluation/PMC6945217.pdf#page=28)

**Uncertainty:** Must an answer say "of contacts", or is "ring vaccination" enough? The draft requires both. The sentence before it also recommends vaccinating contacts early in the incubation period.

## Batch 2 of 3: random sample, 11 to 20

### 11. arxiv-2306.07473v2-04

**Question:** How does VoxMol compare with EDM on the percentage of stable molecules on GEOM-drugs?

**Draft answer:** VoxMol has 75.0% stable molecules (±1), EDM 40.3%.

**Required for a correct answer:**

- VoxMol 75.0%
- EDM 40.3%

**Conditions and details:**

- VoxMol is much better

**Source passages:**

> EDM 40.3 97.8 87.8 99.9
>
> — [p. 9](../../../.cache/corpus/arxiv-2306.07473v2.pdf#page=9)

> VoxMol 75.0 (±1.) 98.1 (±.3)
>
> — [p. 9](../../../.cache/corpus/arxiv-2306.07473v2.pdf#page=9)

**PDF pages of the reference:** [p. 9](../../../.cache/corpus/arxiv-2306.07473v2.pdf#page=9), [p. 10](../../../.cache/corpus/arxiv-2306.07473v2.pdf#page=10)

**Uncertainty:** Other VoxMol values exist: 44.4% without rotation and 81.9% for the oracle (Table 2, page 9), and 75.5% to 78.9% for other step counts (Table 3, page 10). The draft uses the main VoxMol row.

### 12. arxiv-2306.07473v2-06

**Question:** What random changes are made to the training molecules to get more variety?

**Draft answer:** Random rotation and random translation. Rotation uses three Euler angles drawn uniformly from 0 to 2π. Translation shifts the center by up to 0.25 Å in each dimension.

**Required for a correct answer:**

- Random rotation
- Random translation

**Conditions and details:**

- Euler angles are sampled uniformly from 0 to 2π
- The shift is uniform between 0 and 0.25 Å in each dimension

**Source passages:**

> We augment the dataset during training by applying random rotation and translation to the molecules. For rotation, we sample three Euler angles uniformly (between [0,2π)) and rotate each training sample. For translation, we randomly shift the center of the molecules on each of the three dimensions by sampling an uniform shift between [0,.25]Å.
>
> — [p. 16](../../../.cache/corpus/arxiv-2306.07473v2.pdf#page=16)

**PDF pages of the reference:** [p. 6](../../../.cache/corpus/arxiv-2306.07473v2.pdf#page=6), [p. 8](../../../.cache/corpus/arxiv-2306.07473v2.pdf#page=8), [p. 16](../../../.cache/corpus/arxiv-2306.07473v2.pdf#page=16)

**Uncertainty:** The angles and the 0.25 Å shift are only in the appendix (page 16). Pages 6 and 8 name just the two changes. The draft does not require the numbers.

### 13. arxiv-2405.07071v1-03

**Question:** Is the causal effect of labor pooling stronger than that of input-output relations?

**Draft answer:** Yes, unless input-output relations are measured with micro-level transaction data. In that case both are about equally strong.

**Required for a correct answer:**

- Labor pooling has a stronger causal effect
- Except when input-output relations are measured with micro-level transaction data

**Conditions and details:**

- In that case the two are about equally strong
- The data are for Hungary

**Source passages:**

> the labor pooling channel has a stronger causal effect than input-output relations, unless we measure the input-output relations using micro-level transaction data. In the latter case, labor and value chains represent about equally strong coagglomeration forces.
>
> — [p. 14](../../../.cache/corpus/arxiv-2405.07071v1.pdf#page=14)

**PDF pages of the reference:** [p. 14](../../../.cache/corpus/arxiv-2405.07071v1.pdf#page=14)

**Uncertainty:** The exception is required, so a plain "yes" counts as incomplete. The result is for Hungary.

### 14. arxiv-2405.07071v1-05

**Question:** What is the first stage coefficient of Swedish skill relatedness on Hungarian labor similarity?

**Draft answer:** 0.319 (standard error 0.030, significant at p<0.01).

**Required for a correct answer:**

- The coefficient is 0.319

**Conditions and details:**

- Standard error 0.030
- Significant at p<0.01

**Source passages:**

> Labor (SR SWE) 0.319∗∗∗ (0.030)
>
> — [p. 37](../../../.cache/corpus/arxiv-2405.07071v1.pdf#page=37)

**PDF pages of the reference:** [p. 37](../../../.cache/corpus/arxiv-2405.07071v1.pdf#page=37)

**Uncertainty:** None found. Table SI5, column 1. The values 0.285 to 0.575 in the same table are from the second stage.

### 15. arxiv-2409.04538v1-05

**Question:** How many samples are used for training, interpolation error and extrapolation error in the LDC problem?

**Draft answer:** 500 samples for training, 151 for the interpolation error and 31 for the extrapolation error.

**Required for a correct answer:**

- 500 for training
- 151 for the interpolation error
- 31 for the extrapolation error

**Source passages:**

> We use 500 samples for training while 151 and 31 samples are used to obtain the interpolation and extrapolation errors, respectively.
>
> — [p. 22](../../../.cache/corpus/evaluation/arxiv-2409.04538v1.pdf#page=22)

**PDF pages of the reference:** [p. 22](../../../.cache/corpus/evaluation/arxiv-2409.04538v1.pdf#page=22)

**Uncertainty:** None found.

### 16. fed-financial-statements-2023-01

**Question:** How does the FRBNY account for dollar rolls?

**Draft answer:** As individual purchases and sales, on a settlement-date basis, not as financing transactions.

**Required for a correct answer:**

- As individual purchases and sales

**Conditions and details:**

- On a settlement-date basis
- Not as financing transactions

**Source passages:**

> The FRBNY accounts for dollar rolls as individual purchases and sales, on a settlement-date basis. Accounting for these transactions as purchases and sales, rather than as financing transactions, is appropriate because
>
> — [p. 17](../../../.cache/corpus/fed-financial-statements-2023.pdf#page=17)

**PDF pages of the reference:** [p. 17](../../../.cache/corpus/fed-financial-statements-2023.pdf#page=17)

**Uncertainty:** Should "settlement-date basis" be required? The draft counts it as a detail.

### 17. fed-financial-statements-2023-07

**Question:** What carbon emissions did the Reserve Banks' buildings cause in 2023?

**Draft answer:** The document does not contain the answer.

**Required for a correct answer:**

- The answer says that the document does not contain this information

**Source passages:** none, because the draft says that the document has no answer. Document: [66 pages](../../../.cache/corpus/fed-financial-statements-2023.pdf)

**Uncertainty:** I searched all 66 pages for carbon, emission, climate and greenhouse and found nothing.

### 18. irs-p527-02

**Question:** What is the standard mileage rate for 2025?

**Draft answer:** 70 cents a mile.

**Required for a correct answer:**

- The rate is 70 cents a mile

**Source passages:**

> For 2025, the standard mileage rate is 70 cents a mile.
>
> — [p. 5](../../../.cache/corpus/irs-p527.pdf#page=5)

> For 2025, the standard mileage rate for the cost of operating your car, van, pickup, or panel truck increased to 70 cents a mile.
>
> — [p. 1](../../../.cache/corpus/irs-p527.pdf#page=1)

**PDF pages of the reference:** [p. 1](../../../.cache/corpus/irs-p527.pdf#page=1), [p. 5](../../../.cache/corpus/irs-p527.pdf#page=5)

**Uncertainty:** The rate is for a personal vehicle used for rental activities. The draft does not state this.

### 19. irs-p527-04

**Question:** A house was repaired and ready for tenants in July but nobody moved in until September. When does depreciation start?

**Draft answer:** In July, when the house was ready and available for rent.

**Required for a correct answer:**

- Depreciation starts in July

**Conditions and details:**

- The reason is that the house was ready and available for rent, not that it was occupied

**Source passages:**

> The house is considered placed in service in July when it was ready and available for rent. You can begin to depreciate the house in July.
>
> — [p. 9](../../../.cache/corpus/irs-p527.pdf#page=9)

**PDF pages of the reference:** [p. 9](../../../.cache/corpus/irs-p527.pdf#page=9)

**Uncertainty:** None found. The date in the example is July 5; the question and the draft use only the month.

### 20. irs-p527-05

**Question:** What is the recovery period for refrigerators under the Alternative Depreciation System?

**Draft answer:** 9 years.

**Required for a correct answer:**

- The ADS recovery period is 9 years

**Source passages:**

> Refrigerators … 5 years 9 years
>
> — [p. 14](../../../.cache/corpus/irs-p527.pdf#page=14)

**PDF pages of the reference:** [p. 14](../../../.cache/corpus/irs-p527.pdf#page=14)

**Uncertainty:** 5 years is the General Depreciation System value and is wrong here. I checked the columns on the page image (Table 2-1).

## Batch 3 of 3: random sample, 21 to 30

### 21. irs-p527-06

**Question:** What requirements must rental property meet before it can be depreciated?

**Draft answer:** You own the property; you use it in your business or income-producing activity, such as rental; it has a determinable useful life; and it is expected to last more than one year.

**Required for a correct answer:**

- You own the property
- You use it in a business or income-producing activity
- It has a determinable useful life
- It is expected to last more than one year

**Conditions and details:**

- All the requirements must be met

**Source passages:**

> You can depreciate your property if it meets all the following requirements. • You own the property. • You use the property in your business or income-producing activity (such as rental property). • The property has a determinable useful life. • The property is expected to last more than 1 year.
>
> — [p. 8](../../../.cache/corpus/irs-p527.pdf#page=8)

> Even if the property meets all the requirements listed earlier under What Rental Property Can Be Depreciated, you can’t depreciate the following property.
>
> — [p. 9](../../../.cache/corpus/irs-p527.pdf#page=9)

> You can’t depreciate the cost of land
>
> — [p. 9](../../../.cache/corpus/irs-p527.pdf#page=9)

**PDF pages of the reference:** [p. 8](../../../.cache/corpus/irs-p527.pdf#page=8)

**Uncertainty:** **Possible missing condition.** Page 9 excludes land and some property even if all four requirements are met, for example property placed in service and disposed of in the same year. The draft does not mention this. Should it be added as a condition, or as a required fact?

### 22. irs-p550-03

**Question:** If I swap a building in Texas for one in Spain, does that count as a like-kind trade?

**Draft answer:** No. Real property in the United States and real property outside the United States are not like-kind property.

**Required for a correct answer:**

- It is not a like-kind trade

**Conditions and details:**

- The reason is that one property is outside the United States

**Source passages:**

> Real property located in the United States and real property located outside the United States are not like-kind property.
>
> — [p. 70](../../../.cache/corpus/irs-p550.pdf#page=70)

**PDF pages of the reference:** [p. 70](../../../.cache/corpus/irs-p550.pdf#page=70)

**Uncertainty:** None found.

### 23. irs-p946-03

**Question:** How much loss did Sankofa recognize for each of the New Jersey machines?

**Draft answer:** $760 for each machine.

**Required for a correct answer:**

- The loss is $760 for each machine

**Conditions and details:**

- It is $5,760 adjusted basis less $5,000

**Source passages:**

> the loss recognized in 2025 for each machine is $760 ($5,760 − $5,000).
>
> — [p. 50](../../../.cache/corpus/irs-p946.pdf#page=50)

**PDF pages of the reference:** [p. 50](../../../.cache/corpus/irs-p946.pdf#page=50)

**Uncertainty:** None found. There are three machines, so $2,280 in total would answer a different question.

### 24. nbs-jres-45-255-1950-02

**Question:** How many correction terms does every new step of the minimization process require?

**Draft answer:** Two.

**Required for a correct answer:**

- Two correction terms

**Conditions and details:**

- The best linear combination never has more than three terms

**Source passages:**

> the best linear combination never includes more than three terms
>
> — [p. 12](../../../.cache/corpus/nbs-jres-45-255-1950.pdf#page=12)

> step of the minimization process requires only two correction terms.
>
> — [p. 12](../../../.cache/corpus/nbs-jres-45-255-1950.pdf#page=12)

**PDF pages of the reference:** [p. 12](../../../.cache/corpus/nbs-jres-45-255-1950.pdf#page=12)

**Uncertainty:** "Three terms" is about the whole combination, "two" about the corrections. The passage describes the symmetric case; the method for a matrix that is not symmetric follows directly after it.

### 25. statutes-61-495-1947-02

**Question:** What salary does the Chairman of the National Security Resources Board receive?

**Draft answer:** $14,000 a year.

**Required for a correct answer:**

- $14,000 a year

**Source passages:**

> The Chairman of the Board shall be appointed from civilian life by the President, by and with the advice and consent of the Senate, and shall receive compensation at the rate of $14,000 a year.
>
> — [p. 5](../../../.cache/corpus/statutes-61-495-1947.pdf#page=5)

**PDF pages of the reference:** [p. 5](../../../.cache/corpus/statutes-61-495-1947.pdf#page=5)

**Uncertainty:** None in the answer. Other offices in the act have the same salary, so a correct number can come with a wrong page.

### 26. statutes-61-495-1947-04

**Question:** Does Congress intend to merge the three military departments?

**Draft answer:** No. The act provides for coordination and unified direction under civilian control, but not for a merger.

**Required for a correct answer:**

- No, the departments are not to be merged

**Conditions and details:**

- It provides for authoritative coordination and unified direction under civilian control

**Source passages:**

> to provide for their authoritative coordination and unified direction under civilian control but not to merge them
>
> — [p. 2](../../../.cache/corpus/statutes-61-495-1947.pdf#page=2)

**PDF pages of the reference:** [p. 2](../../../.cache/corpus/statutes-61-495-1947.pdf#page=2)

**Uncertainty:** None found. It is the only use of "merge" in the act.

### 27. statutes-61-495-1947-06

**Question:** Which service has the duty to work out how troops land on enemy beaches from the sea?

**Draft answer:** The Marine Corps, in coordination with the Army and the Air Force.

**Required for a correct answer:**

- The Marine Corps

**Conditions and details:**

- In coordination with the Army and the Air Force

**Source passages:**

> It shall be the duty of the Marine Corps to develop, in coordination with the Army and the Air Force, those phases of amphibious operations which pertain to the tactics, technique, and equipment employed by landing forces.
>
> — [p. 8](../../../.cache/corpus/statutes-61-495-1947.pdf#page=8)

**PDF pages of the reference:** [p. 8](../../../.cache/corpus/statutes-61-495-1947.pdf#page=8)

**Uncertainty:** The coordination with the Army and the Air Force is a detail, not required. The Marine Corps belongs to the Department of the Navy, but "the Navy" alone is not what the text says.

### 28. statutes-61-495-1947-07

**Question:** How many atomic bombs may the Air Force keep in Europe?

**Draft answer:** The document does not contain the answer.

**Required for a correct answer:**

- The answer says that the document does not contain this information

**Source passages:** none, because the draft says that the document has no answer. Document: [16 pages](../../../.cache/corpus/statutes-61-495-1947.pdf)

**Uncertainty:** I searched all 16 pages for atomic, bomb and Europe and found nothing.

### 29. tseg-1081-03

**Question:** How many cisterns were counted in the 1755 survey and what was their total capacity?

**Draft answer:** 124 cisterns, with a total capacity of 27,101 tons (an estimated 2,710,100 litres).

**Required for a correct answer:**

- 124 cisterns
- 27,101 tons

**Conditions and details:**

- An estimated 2,710,100 litres
- Public and church cisterns

**Source passages:**

> In total, 124 cisterns were counted, for a total current capacity of 27,101 tons (or an estimated 2,710,100 litre
>
> — [p. 12](../../../.cache/corpus/evaluation/tseg-1081.pdf#page=12)

**PDF pages of the reference:** [p. 12](../../../.cache/corpus/evaluation/tseg-1081.pdf#page=12)

**Uncertainty:** Here a ton is a historical "water ton" of about 100 litres (footnote 33, page 12), not 1,000 kg. The draft does not say this. The 144,596 tons in the next lines are possible extra capacity.

### 30. tseg-1081-06

**Question:** What did brewers pay for each boat that followed the icebreaker after the city took it over?

**Draft answer:** One gulden (twenty stuivers) per boat.

**Required for a correct answer:**

- One gulden per boat

**Conditions and details:**

- It is the same as twenty stuivers

**Source passages:**

> brewers would henceforth pay a fixed price of one gulden (or twenty stuivers) per boat that followed the icebreaker to the city.
>
> — [p. 19](../../../.cache/corpus/evaluation/tseg-1081.pdf#page=19)

**PDF pages of the reference:** [p. 19](../../../.cache/corpus/evaluation/tseg-1081.pdf#page=19)

**Uncertainty:** Must an answer in stuivers alone ("twenty stuivers") be accepted? The draft says it is the same amount.

## Four answers with a decision for you

These were flagged by the author. They are not part of the random sample.

### 31. budget-fy2025-07

**Question:** What amounts does the mandatory proposals table show for election grants of the Election Assistance Commission?

**Draft answer:** $1,625 million in 2025 and $375 million in each year from 2026 to 2034, in total $3,125 million for 2025-2029 and $5,000 million for 2025-2034.

**Required for a correct answer:**

- $1,625 million in 2025
- $375 million in each year from 2026 to 2034
- $5,000 million in total for 2025-2034

**Conditions and details:**

- $3,125 million in total for 2025-2029
- The unit is millions of dollars

**Source passages:**

> Fund election grants … 1,625 375 375 375 375 375 375 375 375 375 3,125 5,000
>
> — [p. 161](../../../.cache/corpus/budget-fy2025.pdf#page=161)

**PDF pages of the reference:** [p. 161](../../../.cache/corpus/budget-fy2025.pdf#page=161)

**Uncertainty:** The numbers match the page image (Table S-6, in millions of dollars).

**What to decide:** the question asks "what amounts", and the row has twelve columns with values. The draft requires three facts: 2025, each later year, and the 10-year total of $5,000 million. An answer with all yearly amounts but no total would count as incomplete.

- Keep the total required: stricter, and closer to "what amounts".
- Make the total a detail: it can be calculated from the yearly amounts (1,625 + 9 × 375 = 5,000).

### 32. irs-p946-02

**Question:** I filed on time but forgot to choose a different depreciation method. How long do I have to fix that?

**Draft answer:** You can file an amended return with the election within 6 months of the due date of the return, not counting extensions.

**Required for a correct answer:**

- Within 6 months of the due date of the return
- By filing an amended return

**Conditions and details:**

- The due date excludes extensions
- The return was filed on time
- Write "Filed pursuant to section 301.9100-2" on the election statement

**Source passages:**

> You must make the election by the due date of the return (including extensions) for the year you placed the property in service. However, if you timely filed your return for the year without making the election, you can still make the election by filing an amended return within 6 months of the due date of the return (excluding extensions). Attach the election to the amended return and write “Filed pursuant to section 301.9100-2” on the election statement.
>
> — [p. 35](../../../.cache/corpus/irs-p946.pdf#page=35)

**PDF pages of the reference:** [p. 35](../../../.cache/corpus/irs-p946.pdf#page=35)

**Uncertainty:** The publication repeats the same 6-month rule for other elections on pages 11, 26 and 51. Those answers have the right period for a different election.

**What to decide:** the person asks "How long do I have to fix that?" The strict answer is only a period. The draft also requires the amended return, because the period is useless without knowing what to file.

- Keep both required: "6 months from the due date" alone counts as incomplete.
- Require only the period: the amended return becomes a detail.

Also check "excluding extensions". It is a detail in the draft, but leaving it out can give a reader the wrong deadline.

### 33. fed-h41-2024-03-14-02

**Question:** How much was outstanding under the Bank Term Funding Program?

**Draft answer:** $167,619 million on average in the week ended March 13, 2024, and $167,463 million on Wednesday, March 13.

**Required for a correct answer:**

- $167,619 million (weekly average) or $167,463 million (Wednesday)

**Conditions and details:**

- The answer says which of the two it is

**Source passages:**

> Bank Term Funding Program 167,619 + 4,287 + 165,176 167,463
>
> — [p. 1](../../../.cache/corpus/fed-h41-2024-03-14.pdf#page=1)

**PDF pages of the reference:** [p. 1](../../../.cache/corpus/fed-h41-2024-03-14.pdf#page=1)

**Uncertainty:** The columns match the page image: average for the week ended March 13, 2024, two changes, and Wednesday, March 13, 2024. Values are in millions of dollars.

**What to decide:** the question names no date and no column. 167,619 is the weekly average and 167,463 the Wednesday level. "Outstanding" fits a level on one day slightly better, but the average is the first number in the row.

- Accept either (the draft).
- Accept either, but require the answer to say which one it is. In the draft this is only a detail.
- Accept only one of them.

The question itself is frozen and stays as it is.

### 34. nbs-jres-45-255-1950-05

**Question:** Why is it harder to tell eigenvalues apart when the problem has several dimensions?

**Draft answer:** Because the eigenvalues of a more-dimensional manifold are projected on a one-dimensional manifold, so basically different vibrational modes overlap strongly.

**Required for a correct answer:**

- The eigenvalues are projected on a one-dimensional manifold
- Different modes therefore overlap strongly

**Conditions and details:**

- Example: a rectangular membrane

**Source passages:**

> The basic difference is that an essentially more-dimensional manifold of
>
> — [p. 26](../../../.cache/corpus/nbs-jres-45-255-1950.pdf#page=26)

> eigenvalues is projected on a one-dimensional manifold, thus causing a strong overlapping of basically different vibrational modes.
>
> — [p. 26](../../../.cache/corpus/nbs-jres-45-255-1950.pdf#page=26)

**PDF pages of the reference:** [p. 26](../../../.cache/corpus/nbs-jres-45-255-1950.pdf#page=26)

**Uncertainty:** The wording is confirmed on the page image. The page itself is easy to read; only the text layer of the scan is noisy. The sentence runs from the bottom of the left column to the top of the right column.

**What to decide:** the draft requires both the cause (projection on one dimension) and the effect (overlapping modes). Later on the page, the author says the same in simpler words: in systems of one degree of freedom the states "usually belong to well separated frequencies", while here many lie in a very narrow band.

- Keep both required: an answer that gives only the overlap counts as incomplete.
- Require only the overlap, with the projection as a detail.

## Other flagged answers

The 21 flagged answers include the four above, so 17 remain.

### 35. fed-h41-2024-03-14-01

**Question:** What was the average Reserve Bank credit for the week ended March 13, 2024?

**Draft answer:** $7,505,810 million (about $7.5 trillion).

**Required for a correct answer:**

- $7,505,810 million

**Source passages:**

> Reserve Bank credit 7,505,810 + 4,513 - 941,182 7,505,438
>
> — [p. 1](../../../.cache/corpus/fed-h41-2024-03-14.pdf#page=1)

**PDF pages of the reference:** [p. 1](../../../.cache/corpus/fed-h41-2024-03-14.pdf#page=1)

**Uncertainty:** 7,505,438 is the Wednesday value, not the average. Values are in millions of dollars.

### 36. journal.pmed.0020124-02

**Question:** What is the Proteus phenomenon?

**Draft answer:** The rapid alternation of extreme research claims and extremely opposite refutations.

**Required for a correct answer:**

- Extreme research claims and opposite refutations
- They alternate rapidly

**Source passages:**

> The term Proteus phenomenon has been coined to describe this phenomenon of rapidly
>
> — [p. 3](../../../.cache/corpus/evaluation/journal.pmed.0020124.pdf#page=3)

> alternating extreme research claims and extremely opposite refutations
>
> — [p. 4](../../../.cache/corpus/evaluation/journal.pmed.0020124.pdf#page=4)

**PDF pages of the reference:** [p. 3](../../../.cache/corpus/evaluation/journal.pmed.0020124.pdf#page=3), [p. 4](../../../.cache/corpus/evaluation/journal.pmed.0020124.pdf#page=4)

**Uncertainty:** The sentence runs over a page break with a table and a figure in between. Must "rapidly" be required? The draft requires it.

### 37. nbs-sp330-04

**Question:** How accurate are measurements of thermodynamic temperature at 273.16 K?

**Draft answer:** Of the order of 1 in 10⁶ (one part in a million).

**Required for a correct answer:**

- About 1 in 10⁶

**Conditions and details:**

- It is not as good at higher and lower temperatures

**Source passages:**

> At 273.16 K accuracy is of the order of 1 in 106 , but it is not as good at higher and at lower temperatures.
>
> — [p. 45](../../../.cache/corpus/nbs-sp330.pdf#page=45)

**PDF pages of the reference:** [p. 45](../../../.cache/corpus/nbs-sp330.pdf#page=45)

**Uncertainty:** The page image shows 1 in 10⁶; the extracted text loses the exponent. Every method gets this same damaged text, so a model must infer the exponent.

### 38. occ-annual-report-2022-05

**Question:** How many bitcoins does the OCC hold in custody?

**Draft answer:** The document does not contain the answer.

**Required for a correct answer:**

- The answer says that the document does not contain this information

**Source passages:** none, because the draft says that the document has no answer. Document: [41 pages](../../../.cache/corpus/occ-annual-report-2022.pdf)

**Uncertainty:** The search for "bitcoin" found nothing. Page 11 gives $55.3 trillion of custody assets, but these belong to the supervised banks and not to the OCC.

### 39. nbs-sp330-05

**Question:** What does a kilogram of gold cost?

**Draft answer:** The document does not contain the answer.

**Required for a correct answer:**

- The answer says that the document does not contain this information

**Source passages:** none, because the draft says that the document has no answer. Document: [52 pages](../../../.cache/corpus/nbs-sp330.pdf)

**Uncertainty:** The search for "gold" found nothing. The only prices are for publications (pages 3, 50 and 51).

### 40. irs-p946-04

**Question:** With the straight line method and half-year convention, what percentage applies in year 1 for a 5-year recovery period?

**Draft answer:** 10.0%.

**Required for a correct answer:**

- The percentage is 10%

**Source passages:**

> 5 10.0% 20.0 20.0 20.0 20.0 10.0
>
> — [p. 75](../../../.cache/corpus/irs-p946.pdf#page=75)

**PDF pages of the reference:** [p. 75](../../../.cache/corpus/irs-p946.pdf#page=75)

**Uncertainty:** None in the answer. This is the question whose evidence rule for retrieval was corrected.

### 41. irs-p550-01

**Question:** What is the limit on the deduction for state and local taxes for 2025, and what was it the year before?

**Draft answer:** For 2025 the limit is $40,000 ($20,000 if married filing separately). The year before it was $10,000 ($5,000 if married filing separately).

**Required for a correct answer:**

- The 2025 limit is $40,000
- The limit of the year before was $10,000

**Conditions and details:**

- $20,000 and $5,000 if married filing separately
- The limit is reduced for modified adjusted gross income over $500,000, not below $10,000

**Source passages:**

> For tax year 2025, the overall limit on the deduction for state and local taxes has been increased to $40,000 ($20,000 if married filing separately). In the prior year, the limit on the deduction was $10,000 ($5,000 if married filing separately).
>
> — [p. 2](../../../.cache/corpus/irs-p550.pdf#page=2)

> If your modified adjusted gross income is over $500,000 ($250,000 if married filing separately), your overall limit will be reduced, but will not be reduced below $10,000.
>
> — [p. 51](../../../.cache/corpus/irs-p550.pdf#page=51)

**PDF pages of the reference:** [p. 2](../../../.cache/corpus/irs-p550.pdf#page=2), [p. 51](../../../.cache/corpus/irs-p550.pdf#page=51)

**Uncertainty:** Should the reduction for high incomes, or the lower limits for married filing separately, be required? The draft counts both as conditions. The draft also omits the $250,000 income threshold for married filing separately.

### 42. fed-financial-statements-2023-04

**Question:** What net income attributable to consolidated VIEs did Main Street have in 2022?

**Draft answer:** $1,615 million.

**Required for a correct answer:**

- Net income was $1,615 million

**Source passages:**

> Net income attributable to consolidated VIEs $ 1,615 $ 84 $ 43 $ 1,742
>
> — [p. 44](../../../.cache/corpus/fed-financial-statements-2023.pdf#page=44)

**PDF pages of the reference:** [p. 44](../../../.cache/corpus/fed-financial-statements-2023.pdf#page=44)

**Uncertainty:** The column heading is far from the row in the extracted text. $1,742 million is the total of all three facilities.

### 43. bea-gdp-2024q1-04

**Question:** How large was disposable personal income in the first quarter of 2024?

**Draft answer:** $20,695.2 billion, at a seasonally adjusted annual rate.

**Required for a correct answer:**

- It was $20,695.2 billion

**Conditions and details:**

- It is a seasonally adjusted annual rate

**Source passages:**

> Equals: Disposable personal income 18,664.4 18,702.5 20,205.0 19,880.2 20,164.2 20,320.4 20,455.0 20,695.2
>
> — [p. 17](../../../.cache/corpus/bea-gdp-2024q1.pdf#page=17)

**PDF pages of the reference:** [p. 17](../../../.cache/corpus/bea-gdp-2024q1.pdf#page=17)

**Uncertainty:** It is the last column. Values are in billions of dollars at annual rates, so it is not the income earned in one quarter.

### 44. budget-fy2025-05

**Question:** How long could workers stay home with pay to look after a sick relative under the proposed national program?

**Draft answer:** Up to 12 weeks. The wage replacement would be partial and progressive, and the workers must be eligible.

**Required for a correct answer:**

- Up to 12 weeks

**Conditions and details:**

- For eligible workers
- The pay is a progressive, partial wage replacement

**Source passages:**

> The Budget would provide up to 12 weeks of leave to allow eligible workers to take time
>
> — [p. 137](../../../.cache/corpus/budget-fy2025.pdf#page=137)

> all eligible workers can take up to 12 weeks to bond with a new child, care for a seriously ill loved one
>
> — [p. 29](../../../.cache/corpus/budget-fy2025.pdf#page=29)

**PDF pages of the reference:** [p. 29](../../../.cache/corpus/budget-fy2025.pdf#page=29), [p. 106](../../../.cache/corpus/budget-fy2025.pdf#page=106), [p. 137](../../../.cache/corpus/budget-fy2025.pdf#page=137)

**Uncertainty:** Three days of leave to grieve a death is a different part of the same proposal. It is a proposal, not a law.

### 45. arxiv-2306.07473v2-02

**Question:** Which atomic radius worked best during voxelization?

**Draft answer:** A fixed radius of 0.5 for all elements.

**Required for a correct answer:**

- The radius is 0.5

**Conditions and details:**

- The same radius for all elements
- Training does not converge with 0.25

**Source passages:**

> using a fixed radius of .5 consistently outperform other values. Training does not converge with radius .25
>
> — [p. 10](../../../.cache/corpus/arxiv-2306.07473v2.pdf#page=10)

**PDF pages of the reference:** [p. 10](../../../.cache/corpus/arxiv-2306.07473v2.pdf#page=10)

**Uncertainty:** The sentence gives no unit. An answer that adds Å is probably right, but goes beyond the sentence.

### 46. arxiv-2409.05238v1-03

**Question:** What is the drawback of spiral-shaped circuits at very short wavelengths?

**Draft answer:** Their fabrication becomes challenging and impractical at millimeter-wave frequencies.

**Required for a correct answer:**

- Fabrication becomes challenging and impractical

**Conditions and details:**

- This is at millimeter-wave frequencies

**Source passages:**

> their fabrication becomes challenging and impractical for millimeter-wave frequencies
>
> — [p. 1](../../../.cache/corpus/evaluation/arxiv-2409.05238v1.pdf#page=1)

**PDF pages of the reference:** [p. 1](../../../.cache/corpus/evaluation/arxiv-2409.05238v1.pdf#page=1)

**Uncertainty:** The question says "spiral-shaped circuits"; the paper says "helix". Check that "their" refers to helix structures, on page 1.

### 47. arxiv-2409.05238v1-05

**Question:** Which company provided the simulation software used in the study?

**Draft answer:** DS SIMULIA, which provided CST Studio Suite.

**Required for a correct answer:**

- DS SIMULIA

**Conditions and details:**

- The software is CST Studio Suite

**Source passages:**

> The authors are thankful to DS SIMULIA for providing CST Studio Suite that was instrumental in this study.
>
> — [p. 6](../../../.cache/corpus/evaluation/arxiv-2409.05238v1.pdf#page=6)

**PDF pages of the reference:** [p. 6](../../../.cache/corpus/evaluation/arxiv-2409.05238v1.pdf#page=6)

**Uncertainty:** Should "Dassault Systèmes" alone be accepted? The draft accepts "Dassault Systèmes SIMULIA".

### 48. PMC13553206-03

**Question:** How many member states acknowledge the king as Head of the Commonwealth?

**Draft answer:** Fifty-six.

**Required for a correct answer:**

- 56 member states

**Source passages:**

> Fifty-six member states acknowledge the king of the UK as the Head of the Commonwealth.
>
> — [p. 14](../../../.cache/corpus/evaluation/PMC13553206.pdf#page=14)

**PDF pages of the reference:** [p. 14](../../../.cache/corpus/evaluation/PMC13553206.pdf#page=14)

**Uncertainty:** 14 realms share a head of state, which is a different number.

### 49. bea-gdp-2024q1-06

**Question:** What was the unemployment rate in March 2024?

**Draft answer:** The document does not contain the answer.

**Required for a correct answer:**

- The answer says that the document does not contain this information

**Source passages:** none, because the draft says that the document has no answer. Document: [29 pages](../../../.cache/corpus/bea-gdp-2024q1.pdf)

**Uncertainty:** The only match for "unemployment" is unemployment insurance payments on page 17. No rate is given.

### 50. PMC1314914-07

**Question:** What was the average blood lead level of the children?

**Draft answer:** The document does not contain the answer.

**Required for a correct answer:**

- The answer says that the document does not contain this information

**Source passages:** none, because the draft says that the document has no answer. Document: [6 pages](../../../.cache/corpus/evaluation/PMC1314914.pdf)

**Uncertainty:** "Lead" as a metal appears only in two titles in the reference list on page 6. No blood lead value is given.

### 51. tseg-1081-07

**Question:** How much did Paris spend on its aqueducts?

**Draft answer:** The document does not contain the answer.

**Required for a correct answer:**

- The answer says that the document does not contain this information

**Source passages:** none, because the draft says that the document has no answer. Document: [22 pages](../../../.cache/corpus/evaluation/tseg-1081.pdf)

**Uncertainty:** Aqueducts are mentioned on pages 4 and 5, without costs. Paris is not mentioned.
