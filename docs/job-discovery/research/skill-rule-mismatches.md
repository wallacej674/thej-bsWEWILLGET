# How often Resume Skill Builder's rules mismatch real postings

Research for ticket #100 on the Job Discovery v1 map (#97). Data downloaded on 15 December 2026 (00:50 UTC on 16 December). Feeds ticket 9 (skill dictionary and seniority classifier).

## Short answer

- **Skills found are mostly right, but whole languages are missed.** Of 1,336 skill hits on cleaned text, 73 (5.5%) are the wrong meaning and 44 (3.3%) land in the wrong skill. The bigger problem is misses: the C++, C# and C patterns can never match, and the Go pattern finds 11 of the 115 postings that name Go. That is 204 missed language mentions.
- **A few patterns are mostly wrong.** `spring` is wrong in 38 of 39 postings. `oracle` is wrong in 5 of 5. `rest` is wrong in 10 of 48 ("the rest of the company").
- **The level rule drops early-career postings.** `classify_level` labels 183 of 416 kept postings (44%) as senior. For 178 of them, the senior word is only in the description. 19 of those are internship, new-grad or "Engineer I" postings. 11 of 30 software internships are dropped this way.
- **The "entry" label is also wrong a quarter of the time.** 16 of 61 entry labels (26%) come from description words like "mentor junior engineers" or "Graduate degree".
- **Common skills are missing.** GCP, Azure, Linux, Rust, Scala, Spark, Kafka, Ruby, DNS, Kotlin, Swift, PyTorch, HTML and CSS all appear in more postings than several catalog skills (Angular, Django, Flask, Redis).

## Sources

- Job boards, one request each, fetched one after another with a generic User-Agent:
  - Greenhouse: `https://boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true` for `airbnb`, `cloudflare`, `coreweave`, `databricks`, `datadog`, `instacart`, `ixllearning`, `mixpanel`, `nuro`, `roblox`, `stripe`, `twilio`, `twitch`.
  - Lever: `https://api.lever.co/v0/postings/conversica?mode=json`.
- Resume Skill Builder rules, at commit [`b099944`](https://github.com/KareemOmran123/Resume-Skill-Builder/tree/b099944f0f100709e75a84a1ccd49a8d2ade5097) (read in a local clone; nothing was imported or run):
  - [`skills_catalog.py`](https://github.com/KareemOmran123/Resume-Skill-Builder/blob/b099944f0f100709e75a84a1ccd49a8d2ade5097/backend/src/skillpulse_ingest/skills_catalog.py): the 27 skills and their patterns.
  - [`skill_extract.py`](https://github.com/KareemOmran123/Resume-Skill-Builder/blob/b099944f0f100709e75a84a1ccd49a8d2ade5097/backend/src/skillpulse_ingest/skill_extract.py): `clean_text` and `extract_skill_counts`.
  - [`role_match.py`](https://github.com/KareemOmran123/Resume-Skill-Builder/blob/b099944f0f100709e75a84a1ccd49a8d2ade5097/backend/src/skillpulse_ingest/role_match.py): `classify_level`, `ENTRY_TOKENS`, `EXCLUDE_SENIOR`, `YOE_PATTERNS_ENTRY`.
  - [`sources/careers.py`](https://github.com/KareemOmran123/Resume-Skill-Builder/blob/b099944f0f100709e75a84a1ccd49a8d2ade5097/backend/src/skillpulse_ingest/sources/careers.py): `_is_software_title` (line 368), `_strip_html` (line 47), `_matches_query` (line 358).
  - [`pipeline.py`](https://github.com/KareemOmran123/Resume-Skill-Builder/blob/b099944f0f100709e75a84a1ccd49a8d2ade5097/backend/src/skillpulse_ingest/pipeline.py) and [`workflow.py`](https://github.com/KareemOmran123/Resume-Skill-Builder/blob/b099944f0f100709e75a84a1ccd49a8d2ade5097/backend/src/skillpulse_ingest/workflow.py): which text each rule sees.
- Background: [resume-skill-builder-notes.md](../resume-skill-builder-notes.md), "Fix rather than copy" and "Levels: theirs versus ours".

## The data

| Board | Provider | Open postings | Kept by title filter | Software (by reading titles) | Other tech | Not tech | Early-career software titles |
|---|---|---:|---:|---:|---:|---:|---:|
| airbnb | Greenhouse | 172 | 4 | 3 | 1 | 0 | 0 |
| cloudflare | Greenhouse | 554 | 94 | 55 | 35 | 4 | 3 |
| coreweave | Greenhouse | 332 | 24 | 10 | 14 | 0 | 0 |
| databricks | Greenhouse | 791 | 45 | 38 | 5 | 2 | 10 |
| datadog | Greenhouse | 403 | 37 | 3 | 33 | 1 | 2 |
| instacart | Greenhouse | 107 | 4 | 3 | 1 | 0 | 1 |
| ixllearning | Greenhouse | 110 | 10 | 10 | 0 | 0 | 2 |
| mixpanel | Greenhouse | 38 | 4 | 1 | 3 | 0 | 0 |
| nuro | Greenhouse | 90 | 12 | 11 | 0 | 1 | 0 |
| roblox | Greenhouse | 258 | 28 | 25 | 0 | 3 | 10 |
| stripe | Greenhouse | 735 | 116 | 88 | 28 | 0 | 22 |
| twilio | Greenhouse | 102 | 24 | 13 | 10 | 1 | 0 |
| twitch | Greenhouse | 43 | 14 | 14 | 0 | 0 | 12 |
| conversica | Lever | 2 | 0 | 0 | 0 | 0 | 0 |
| **Total** | | **3,737** | **416** | **274** | **130** | **12** | **62** |

"Early-career" means the title says intern, new grad, early career, associate, junior or "Engineer I". Conversica's two postings are sales jobs, so the Lever board adds nothing here.

## Method

1. A scratch script, kept outside the repository, copies the 27 skill patterns, `classify_level` and `_is_software_title` by hand. It applies them the same way the original does: case-insensitive, title plus description, one hit per posting per skill.
2. **Two versions of the text.** "Clean" text unescapes the Greenhouse HTML first, then strips tags. "As built" copies the original order: `clean_text` strips tags before unescaping, so Greenhouse's escaped tags (`&lt;p&gt;`) survive as HTML source. Most counts below use clean text, so they measure the patterns, not the cleaning bug. The cleaning bug is measured on its own.
3. **Population.** All counts are over the 416 postings the original title filter keeps, unless a row says otherwise. For missing skills there is a second column over 1,049 software titles at every level, because our plan stores every tech posting.
4. **Reading.** I read all 416 kept titles and grouped them. I read every match of the suspicious patterns (308 matches). I read a random sample of 150 posting-skill hits from all skills. I read 40 random senior drops and all 18 entry labels that don't come from the title.
5. Judgments were then applied to every match with simple rules that reproduce the reading (for example, "rest" after "the " is wrong). Patterns not read in full (Python, Java, AWS, SQL and others) are assumed right. The random sample supports that: every one of their hits in it was right.

## 1. The title filter (`_is_software_title`)

Source: `sources/careers.py` line 368, run on all 3,737 postings.

- 1,397 titles contain an include word ("engineer", "developer", "software" and so on). 416 are kept (11% of all postings).
- 977 are dropped by senior words in the title: "senior" 525, "staff" 205, "manager" 173, "principal" 74, "sr." 74, "director" 22 (titles can have several). That is by design, but it means the original never stored a senior posting.
- 4 are dropped by the other exclude words ("Data Center Design Engineer", "Executive Assistant" and similar). All 4 are rightly dropped.

**What it keeps wrongly.** Of the 416 kept titles, 274 (66%) are software roles. 130 (31%) are other tech roles that a software job-seeker would not want by default:

| Other tech role | Kept postings |
|---|---:|
| Sales, presales, customer, solutions or partner engineers and architects | 53 |
| Technical support, escalations, IT support | 26 |
| Integration and technical operations engineers | 20 |
| Network, hardware, fleet and data-center operations | 19 |
| Business and internal systems (Jira, ERP, marketing tools) | 7 |
| Developer advocacy and community | 5 |

12 (3%) are not tech jobs at all: "Head of Developer GTM" (4), "Developer Engagement Representative" (3), "Engineering Compensation Partner", "AV & Event Engineer", "Software Operations Specialist", "Technical Enablement Specialist" and "AVP, Field Engineering". The word "engineer" or "developer" in the title is the only reason they pass.

10 kept titles are senior but use words the filter doesn't check: "Distinguished Engineer" (3), "Head of" (4), "AVP", "Architect, Software Engineering" and "Machine Learning Engineer 4". The level rule still drops all 10: one through the title word "Architect", nine through description words.

**What it drops wrongly.** 17 software or machine-learning titles have no include word: "Applied Scientist" (3), "Machine Learning Research Scientist" (4), "AI Research Scientist" (2), "Member of Technical Staff" (1) and 7 internships ("Research Science Intern" (2), "Applied Science Intern", "Data Science Intern", "Machine Learning PhD Intern" and two PhD scientist interns). Another 7 are data analyst titles, which may or may not count as tech.

## 2. Level rules (`classify_level`)

Source: `role_match.py` line 63. The original runs it on the title plus the description (`careers.py` line 358 and `pipeline.py` line 115). On the 416 kept postings, clean and as-built text give the same labels.

| Label | Postings | Share |
|---|---:|---:|
| `senior_excluded` | 183 | 44% |
| `any` (no level found) | 172 | 41% |
| `entry` | 61 | 15% |

### Senior drops come from the description

- Only 5 of the 183 senior labels come from the title (all "Architect"). **178 (97%) come from the description only.**
- Postings with each word: "lead" 108, "manager" 51, "senior" 43, "architect" 35, "staff" 12, "director" 7, "principal" 6, "sr" 6. 123 postings have just one of these words; for 65 of them it is "lead".
- **Reading 40 random drops:** in 34 the word is about someone else or is a verb, for example "mentored by senior engineers", "support from your manager", "may lead to consideration" or "Architect and build". One was unclear. Only 5 described this job as senior, and 3 of those already had senior titles the title filter missed. So about 85% of description-only drops rest on a false signal.

What the 178 titles say:

| Title group | Title level | Dropped as senior |
|---|---|---:|
| Software | Internship | 11 |
| Software | New grad or early career | 3 |
| Software | Entry ("Engineer I", "Associate") | 5 |
| Software | No level in title | 75 |
| Software | II, L2, L3 or higher | 14 |
| Other tech | any | 61 |
| Not tech | any | 9 |

**19 of the 178 are clearly early-career by title.** Examples: "Software Engineer, Intern" ("the support of your manager"), "[2027] Software Engineer, Rendering - Early Career" ("mentored by senior engineers"), "Software Engineer I, Payments" ("report to the Senior Engineering Manager"). For the 75 software titles with no level, a rough years-of-experience parse finds 15 asking for 2 years or fewer, 19 for 3 to 4, 17 for 5 or more and 24 that give no number.

### How internship and new-grad postings are labeled

| Title level (software titles kept) | Postings | Labeled `entry` | Labeled `senior_excluded` |
|---|---:|---:|---:|
| Internship | 30 | 19 | 11 (37%) |
| New grad or early career | 20 | 17 | 3 (15%) |
| Entry ("Engineer I", "Associate") | 12 | 7 | 5 (42%) |
| **All early-career** | **62** | **43** | **19 (31%)** |

- There is no internship label. Every intern that survives is labeled `entry`, the same as a new grad.
- Counting the 7 interns the title filter drops, only 43 of 69 early-career software postings (62%) would reach an "entry" report.

### Entry labels that are wrong

Of 61 `entry` labels, 43 come from a title word and 2 from "1-3 years" in the description. Those look right. **The other 16 (26%) come from description words, and all 16 are wrong:**

| Word found | Postings | What the posting said |
|---|---:|---|
| "junior" | 7 | "mentor junior engineers", "junior team members" |
| "graduate" | 4 | "Graduate degree in a quantitative" field |
| "associate" | 3 | "Associate-level network certification" |
| "graduate", "entry-level", "internship" | 1 | "not intended for internship, new graduate, or entry-level" applicants |
| "internship" | 1 | "3+ years of non-internship" experience |

### Smaller level problems

- **Years with an en dash are missed.** `YOE_PATTERNS_ENTRY` only allows a hyphen. 4 postings match a hyphen range such as "1-3 years"; 3 more write it with an en dash ("1–3 years") and are missed.
- **`junior_mid` can never be produced.** `models.py` lists it as a query level, but `classify_level` only returns `entry`, `any` or `senior_excluded`. A "Junior/Mid" query would match no careers postings.

## 3. Skill patterns (`skills_catalog.py`)

Source: `skills_catalog.py` and `skill_extract.py`, run on the 416 kept postings.

### Every catalog skill

"Correct" removes hits judged wrong meaning, wrong skill or not a skill ask (see the next table). Patterns not read in full are counted as correct.

| Skill | Postings (clean text) | Share | As built | Correct | Main problem |
|---|---:|---:|---:|---:|---|
| Python | 171 | 41.1% | 171 | 171 | |
| Debugging | 159 | 38.2% | 159 | 159 | A process word, not a hard skill |
| JavaScript / TypeScript | 117 | 28.1% | 118 | 117 | 12 only via names like "Node.js"; `ts` never matches |
| AWS | 107 | 25.7% | 107 | 107 | |
| SQL / Databases | 103 | 24.8% | 103 | 98 | `oracle` is ERP or cloud; Snowflake as a customer name |
| Java | 95 | 22.8% | 95 | 95 | |
| Docker / Containers | 87 | 20.9% | 93 | 47 | 40 only because Kubernetes is mentioned |
| Kubernetes | 76 | 18.3% | 76 | 76 | |
| CI/CD | 57 | 13.7% | 57 | 57 | |
| React | 52 | 12.5% | 52 | 49 | "vehicles can react quickly" |
| REST APIs | 52 | 12.5% | 52 | 41 | "the rest of", "Amazon Web Services" |
| Spring | 39 | 9.4% | 39 | 1 | "Spring Health", "Spring 2028" |
| Git / Version Control | 37 | 8.9% | 39 | 25 | "GitHub Copilot", "GitHub Actions" |
| PostgreSQL | 35 | 8.4% | 35 | 35 | |
| Node.js | 33 | 7.9% | 59 | 26 | "node or cluster problems" |
| Terraform | 28 | 6.7% | 28 | 28 | |
| GraphQL | 19 | 4.6% | 19 | 19 | |
| MySQL | 19 | 4.6% | 19 | 19 | |
| Microservices | 18 | 4.3% | 18 | 18 | |
| Agile | 11 | 2.6% | 11 | 6 | "agile builders"; also a process word |
| Go | 11 | 2.6% | 11 | 11 | Misses 104 postings that name Go |
| Redis | 5 | 1.2% | 5 | 5 | |
| Angular | 2 | 0.5% | 2 | 2 | |
| Django | 2 | 0.5% | 2 | 2 | |
| Flask | 1 | 0.2% | 1 | 1 | |
| C++ | 0 | 0% | 0 | 0 | Pattern can't match; 59 postings name C++ |
| C# | 0 | 0% | 0 | 0 | Pattern can't match; 17 postings name C# |
| C | 0 | 0% | 0 | 0 | Patterns too narrow; 24 postings name C |

51 of 416 postings (12%) get no catalog skill at all.

### Suspicious patterns, read in full

| Pattern | Postings matched | Wrong meaning | Rate | Typical wrong text |
|---|---:|---:|---:|---|
| `spring` | 39 | 38 | 97% | "Spring Health" benefit (26), "Winter/Spring" terms and graduation dates (12) |
| `oracle` | 5 | 5 | 100% | "Oracle ERP Cloud", "Oracle Fusion", "Oracle Cloud" |
| `web services` | 5 | 3 | 60% | "Amazon Web Services" counted as REST |
| `agile` | 11 | 5 | 45% | "agile builders", "an agile, fast-moving environment" |
| `github` | 14 | 4 (+5 wrong skill, +4 not a skill ask) | 29% | "GitHub Copilot"; "GitHub Actions" is CI; "GitHub repositories" as a portfolio link |
| `snowflake` | 9 | 2 | 22% | Snowflake in a list of customers |
| `rest` / `restful` | 48 | 10 | 21% | "the rest of the company" |
| `node` | 33 (59 as built) | 7 (33 as built) | 21% (56%) | "troubleshooting node or cluster problems"; HTML attribute `data-path-to-node` |
| `react` | 52 | 3 | 6% | "vehicles can react quickly", "ReAct" agent pipelines |
| `container` | 33 (39 as built) | 0 (6 as built) | 0% (15%) | HTML `class="container"` |
| `js` | 19 | 0 | 0% | Not wrong, but 18 of 19 are "Node.js", "Next.js" or "Three.js" |
| `golang`, `go` + "services" | 11 | 0 | 0% | Precise, but see misses below |
| `git`, `gitlab`, `rds`, `http api`, `scrum` | 29 | 0 | 0% | |
| `ts`, `c`, `c++`, `c#` | 0 | | | Never match (see misses) |

### Overall

| Measure | Hits | Share |
|---|---:|---:|
| Posting-skill hits on clean text | 1,336 | 100% |
| Right | 1,215 | 90.9% |
| Wrong meaning | 73 | 5.5% |
| Right word, wrong skill (Kubernetes under Docker, GitHub Actions under Git) | 44 | 3.3% |
| Mention but not a skill ask ("GitHub repositories") | 4 | 0.3% |

- **The random sample agrees.** Of 150 random hits, 11 (7.3%) were the wrong meaning and 4 (2.7%) the wrong skill.
- **As built, it is worse.** Because of the cleaning order, 32 postings (7.7%) gain a skill from HTML code: Node.js 26 (`data-path-to-node`), Docker 6 (class names such as `container`), Git 2 (a blog link with "github" in the URL) and JavaScript 1 (`data-js-controller`). That makes 108 of 1,371 hits (7.9%) the wrong meaning. Node.js goes from 33 postings to 59.
- **Process words.** "Debugging" fires in 159 postings (38%), the second most common skill. It is high in support and sales roles (67 of 142 non-software postings). The noise list in `sprint0.md` §6 says words like this should not count.
- **Overlapping buckets.** 40 of 87 Docker hits come only from Kubernetes. 11 of 103 SQL hits come only from PostgreSQL, MySQL or Redis, which also have their own buckets. 27 postings say TypeScript but not JavaScript, and the single bucket can't show that.

### Misses: languages the patterns can't see

| Language | Postings that name it | Counted by the rules |
|---|---:|---:|
| Go or Golang | 115 | 11 |
| C++ | 59 | 0 |
| C | 24 | 0 |
| C# | 17 | 0 |
| **Total** | **215** | **11** |

- **C++ and C# can never match normal text.** The patterns are `\bc\+\+\b` and `\bc#\b`. A word boundary after `+` or `#` needs a letter or digit next, so "C++ and Go" and "C#/.NET" fail. Only text like "C++17" would match.
- **Go is listed but not found.** The pattern needs "golang" or "Go" followed by "services", "engineer" and similar. Lists like "Python, Go, or Rust" or "Proficiency in Go" are missed. A list-aware pattern found 112 mentions; all 30 sampled were right.
- **C needs "C language", "C developer" or "C programming".** Postings write "C/C++", "Rust and C" or "in C".
- These 204 misses are more than the 121 wrong hits. Fixing them matters more than fixing the loose patterns.

## 4. Common skills missing from the catalog

Counts are postings that mention each term, on clean text. "Kept" is the 416 postings the title filter keeps; "software" is the 274 software titles among them; "all levels" is 1,049 software titles including senior ones. Ambiguous terms use case-sensitive patterns and were spot-checked (8 contexts each). One fix came from that check: "Unity" is almost always Databricks' "Unity Catalog", not the game engine.

| Term | Kept (416) | Software (274) | All levels (1,049) |
|---|---:|---:|---:|
| DNS | 97 (23%) | 57 (21%) | 146 (14%) |
| GCP / Google Cloud | 71 (17%) | 43 (16%) | 181 (17%) |
| Azure | 66 (16%) | 36 (13%) | 161 (15%) |
| Linux | 56 (13%) | 29 (11%) | 106 (10%) |
| Ruby | 51 (12%) | 34 (12%) | 55 (5%) |
| Spark | 42 (10%) | 38 (14%) | 136 (13%) |
| Bash / shell | 41 (10%) | 12 (4%) | 38 (4%) |
| Scala | 36 (9%) | 32 (12%) | 134 (13%) |
| Rust | 35 (8%) | 35 (13%) | 123 (12%) |
| Grafana | 35 (8%) | 20 (7%) | 58 (6%) |
| TLS / SSL | 28 (7%) | 13 (5%) | 31 (3%) |
| TCP/IP | 27 (6%) | 13 (5%) | 34 (3%) |
| Prometheus | 26 (6%) | 15 (5%) | 53 (5%) |
| S3 / EC2 / Lambda | 26 (6%) | 24 (9%) | 51 (5%) |
| Jira | 26 (6%) | 5 (2%) | 13 (1%) |
| Kafka | 23 (6%) | 19 (7%) | 74 (7%) |
| BGP | 21 (5%) | 6 (2%) | 21 (2%) |
| LangChain / LangGraph | 18 (4%) | 18 (7%) | 31 (3%) |
| Kotlin | 16 (4%) | 12 (4%) | 22 (2%) |
| PyTorch | 15 (4%) | 14 (5%) | 48 (5%) |
| ClickHouse | 15 (4%) | 15 (5%) | 49 (5%) |
| Android | 14 (3%) | 10 (4%) | 34 (3%) |
| gRPC | 14 (3%) | 14 (5%) | 37 (4%) |
| Pandas | 14 (3%) | 14 (5%) | 17 (2%) |
| scikit-learn | 14 (3%) | 14 (5%) | 18 (2%) |
| Swift | 13 (3%) | 9 (3%) | 15 (1%) |
| HTML | 12 (3%) | 8 (3%) | 19 (2%) |
| CSS | 12 (3%) | 9 (3%) | 22 (2%) |
| PHP | 12 (3%) | 0 | 0 |
| React Native | 12 (3%) | 8 (3%) | 12 (1%) |
| Airflow | 6 (1%) | 6 (2%) | 37 (4%) |
| Flink | 5 (1%) | 5 (2%) | 28 (3%) |
| Lua / Luau | 7 (2%) | 2 (1%) | 25 (2%) |
| CUDA | 2 (0.5%) | 2 (1%) | 19 (2%) |
| TensorFlow | 2 (0.5%) | 1 (0.4%) | 15 (1%) |
| Next.js | 4 (1%) | 4 (1%) | 7 (1%) |
| Vue | 2 (0.5%) | 1 (0.4%) | 9 (1%) |

Broad topics also appear often but are not single tools: distributed systems (37% of all-level software titles), machine learning (33%), LLMs or generative AI (22%), testing (26%), security and observability. Ticket 9 needs to decide whether topics like these count.

**Board bias.** These boards are few and large, so each company's own stack shows up strongly: DNS, BGP and TLS at Cloudflare; Spark and Scala at Databricks; Ruby at Stripe; Lua at Roblox. PHP appears only in sales and support postings. Counts from more boards will shift the order.

## What this means for the skill dictionary

These are inputs for the ticket 9 grilling, not decisions.

- **Test every pattern against real text before shipping.** The worst bugs (C++ and C# never matching, Go missing 9 of 10 mentions, Spring matching a benefits provider) would show up in the first test against a few dozen postings. Keep a small set of real posting snippets as test cases.
- **Symbols need custom boundaries.** C++, C#, .NET and Node.js need lookarounds such as `(?<![\w+])c\+\+(?!\w)`, not `\b`.
- **Single-word names need context.** Go, C, R, Rust, Swift, Spark, Ruby and Unity are also ordinary words. Case-sensitive matching plus a list or phrase context worked well here. Drop or tighten `spring`, `rest`, `oracle` and bare `node`.
- **One pattern, one skill.** Kubernetes inside "Docker / Containers", PostgreSQL inside "SQL / Databases" and "GitHub Actions" inside Git all double count. A parent group such as "Databases" can sum children instead.
- **Clean the text first.** Unescape, then strip tags (as `job_posting_document.py` already does). Otherwise HTML attributes add false skills to about 8% of postings.
- **Process words.** "Debugging" would be the second most common skill if kept. "Agile" is often an adjective. Decide whether either is shown.
- **Levels from the title.** Description words cause 97% of senior drops and all wrong entry labels. Keep a separate internship level, and use the description only for years of experience, accepting en dashes and ranges like "2–12+ years".
- **The title filter needs a second look.** It lets sales, support and non-tech jobs through (34% of what it keeps) and misses scientist and research titles, including 7 internships. Ticket 9's role family rules could fix both.

## Limits

- One snapshot of 14 boards on one day. Nearly all are large companies.
- One reader judged every match. Rules built from that reading were then applied to all matches.
- Patterns not read in full were assumed right; the 150-hit random sample found no errors in them.
- The years-of-experience parse and the missing-skill patterns are rough, made for counting, not for production.
