# RFC-003: Performance table, oversight timeline and leadership tracker (U6, U7, U8)

| Field | Value |
|---|---|
| Date | 19 Dec 2026 (Africa/Johannesburg) |
| Environment | DEV (local repository, branch `rfc/001-scoping`; nothing pushed, merged or deployed) |
| Status | PENDING REVIEW |
| Rollback | Revert this commit; the previous state is the RFC-002 commit |

## Goal

Add three sourced datasets and three draft pages: U6 performance, U7 the Madlanga Commission and Parliament ad hoc committee timeline, and U8 the leadership tracker. Refresh the oversight and leadership records to 19 Dec 2026.

## U6: performance

Builder: `pipeline/build_performance.py`. It reads CrimeWatch SA's derived SAPS Q2 2026/27 files and does not copy them into this repository. Output: `data/performance.json`.

| Measure | Figure |
|---|---|
| Murders, Jul-Sep 2026 (national row) | 5 590 |
| Murders, Jul-Sep 2025 (national row) | 5 794 |
| Change | 204 fewer (3.5%) |
| Province rows | Eastern Cape 1 068; Free State 197; Gauteng 1 418; KwaZulu-Natal 1 090; Limpopo 160; Mpumalanga 242; Northern Cape 83; North West 223; Western Cape 1 109. Sum 5 590 |
| Station rows | Sum 5 590 nationally. Eastern Cape station rows sum to 1 064 (4 fewer than the province row); Western Cape station rows sum to 1 113 (4 more). CrimeWatch SA lists the districts Amathole and City of Cape Town as Disputed for this reason |
| Top 30 stations by Jul-Sep 2026 murders | 30 rows, all joined to a station key and a CrimeWatch SA profile path. Highest: Delft 66, Khayelitsha 66, Harare 65. No tie crosses the rank-30 cut-off (30 murders) |
| Murder detection rate, 2025/26 | 9,50% (10 741 of 113 064), target 60%, not achieved |
| Contact crime detection rate, 2025/26 | 49,25%, target 60% |
| Predetermined targets achieved, 2025/26 | 52,13%, with 100% of the R120,889 billion budget spent |
| Targets achieved by programme | Administration 37,93%; Visible Policing 70,83%; Detective Services 40,91%; Crime Intelligence 58,33%; Protection and Security Services 71,43% |
| Detectives placed | 2 444 against a target of 4 000 (PMG meeting summary) |

Detection and targets figures are typed from the SAPS presentation on its 2025/26 annual report to the Select Committee on Security and Justice (22 Oct 2026), read live.

Discrepancy, labelled Disputed: the SAPS table shows 204 fewer murders. The Acting Minister's speech of 20 Nov 2026 says "between 1 July and 30 September this year, there were over 1 600 fewer murders than the same period last year". The speech does not explain the difference. The site uses the SAPS table figure.

## U7: oversight timeline

Output: `data/oversight_timeline.json`, refreshed 19 Dec 2026.

- Parliament's ad hoc committee met virtually on Mon 14 Dec 2026 to consider witness responses to its draft report, and adopted its final report with minor amendments, ahead of its 31 Dec 2026 deadline (TimesLIVE, 15 Dec 2026; Eyewitness News, 14 Dec 2026). Members agreed to incorporate the final amendments before submitting the report to the Speaker. No source found by 19 Dec 2026 reports that the report has been submitted or tabled.
- Late amendments: a recommendation to open a criminal perjury case against former IDAC head Adv Andrea Johnson; and a revised recommendation on DA MP Dianne Kohler-Barnard, so that the Joint Standing Committee on Intelligence first determines the classification status of the information.
- Suspended Police Minister Senzo Mchunu disputed the provisional findings (TimesLIVE, 9 Dec 2026). On 17 Dec 2026 he said he would not comment on the ad hoc committee's work and that he was eagerly awaiting the commission's final report (Briefly, 18 Dec 2026).
- Acting Police Minister Firoz Cachalia did testify before the Madlanga Commission on Tue 15 Dec 2026 (Day 208), his first appearance as a witness, and addressed the SAPS reset. The commission ended its 2026 public hearings that day and adjourned to 13 Jan 2027. A commission statement said it had heard 128 witnesses over 208 days. The final report is due Mon 25 Jan 2027 (Presidency, 19 Sep 2026).
- Other hearings 9-14 Dec: Day 204 and Day 205, former head of the National Prosecuting Authority Adv Shamila Batohi; Day 206, Minister in the Presidency Khumbudzo Ntshavheni; Day 207, head of the National Prosecuting Authority Adv Andy Mothibi.

Privacy: private people who are accused or referred are named only by initials and description, for example "B.M. (described as a political fixer)" and "V.M. (a businessman)". Source links are kept as published. Where a link address contains a name, the link text gives the outlet and publication date only. Link text follows "<outlet>, <YYYY-MM-DD>", or "undated" where the source shows no publication date.

## U8: leadership

Output: `data/leadership.json`, as of 19 Dec 2026.

- Lt-Gen Nhlanhla Mkhwanazi: Cabinet concurred on 25 Nov 2026 and the appointment as national head of the Hawks was announced on 27 Nov 2026. On 29 Nov 2026 the acting minister said Parliament still had to be informed, with a 14-day period while Parliament is in session. No source found by 19 Dec 2026 says whether Parliament has been informed or whether that period has ended. News24's standfirst on 16 Dec 2026 described the Hawks as "now led by" Mkhwanazi, which does not settle the parliamentary step.
- Maj-Gen Phumelele Makoba: acting KwaZulu-Natal provincial commissioner; on 10 Dec 2026 she said her acting appointment runs to 30 Mar 2027.
- Firoz Cachalia: acting Minister of Police; testified on 15 Dec 2026.
- Senzo Mchunu: Minister of Police on special leave since 13 Jul 2025; denies the allegations.
- Gen Fannie Masemola: National Commissioner; resumed full duties on 19 Oct 2026 after the President uplifted his suspension (Presidency, 16 Oct 2026). Charges withdrawn on 22 Sep 2026.
- Lt-Gen Puleng Dimpane, Maj-Gen Charity Mmatlala Matlou and Maj-Gen Dipuo Sylvia Ramorena-Tsoai: served with notices of intention to suspend over the weekend before 13 Dec 2026. A notice is not a suspension.
- Lt-Gen Shadrack Sibiya: former Deputy National Commissioner; resigned on 12 Oct 2026 and SAPS terminated his employment with immediate effect. Source is the independent Madlanga Commission archive's witness page, which shows no publication date.

## Draft site and gates

- `pipeline/build_site.py` adds `/performance/`, `/oversight/` and `/leadership/`, each with the DRAFT banner and `noindex, nofollow`, and adds links to all sections on the home page and in the navigation.
- `pipeline/popia_gate.py` requires and validates the three new JSON files (`pipeline/oversight_schemas.py`): allowlisted fields, non-empty lists, province sums equal to the national total, top-30 keys in the station master list, link text format, and links listed in the dataset sources.
- `pipeline/privacy_names.py` fails the data gate if the oversight or leadership data names, outside a source URL, a private person who must be referred to by initials. Names are stored there only as hashes. The check is limited to those datasets because a Limpopo police station carries one of the surnames.
- `pipeline/site_gate.py` requires the new pages, checks that external source links on the oversight and leadership pages use outlet-and-date link text, and checks visible text on the new pages for those private names.
- The generic registration-token check now ignores the outlet name News24, which otherwise matched the token pattern.

## Gaps

- Whether the ad hoc committee's final report has been submitted to the Speaker is not confirmed.
- The status of Parliament's 14-day step for the Hawks appointment is not confirmed either way.
- The SAPS quarterly report PDF could not be fetched directly from the shell because of a TLS certificate error; the figures were checked against CrimeWatch SA's derived files from the SAPS workbook.
