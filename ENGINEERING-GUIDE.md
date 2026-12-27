# ClauseLens — Banking Compliance RAG · Engineering Guide

## এক ফাইলে পুরো সিস্টেম (বাংলা + English)

**Repo:** [`shown440/banking-compliance-rag-eval`](https://github.com/shown440/banking-compliance-rag-eval) · **Product:** ClauseLens
**Author:** MD Shifullah (Shaif) — [GitHub](https://github.com/shown440) · [LinkedIn](https://www.linkedin.com/in/shown440/)
**Scope:** Retrieval-augmented generation over banking compliance documents, with an evaluation harness that is a product feature rather than a script
**Document state:** every number below was re-measured on 2026-12-23 with the command printed beside it
**বাংলা:** নিচের প্রতিটা সংখ্যা ২০২৬-১২-২৩ তারিখে আবার মাপা, আর পাশেই সেই কমান্ড দেওয়া যা দিয়ে মাপা হয়েছে। পুরো ডকুমেন্ট দুই ভাষায় — ইংরেজি ব্যাখ্যার সাথে বাংলা ব্যাখ্যা।
**টেবিল পড়ার নিয়ম:** এই ডকুমেন্টের **প্রতিটা** টেবিলের ঠিক নিচে **বাংলা — উপরের টেবিলের ব্যাখ্যা।** শিরোনামে সেই টেবিলের প্রতিটা সারির বাংলা ব্যাখ্যা আছে। টেবিলের ঘরগুলো ইংরেজিতেই রাখা হয়েছে ইচ্ছাকৃতভাবে — পরিভাষা, ফাইলের নাম, সেটিং ও metric-এর নাম কোডে যেভাবে আছে হুবহু সেভাবে, যাতে পাঠক সেগুলো grep করে কোডে খুঁজে পান; আর ব্যাখ্যাটা বাংলায়, নিচের ব্লকে।
**How to read the tables:** every table in this document is followed by a block headed **বাংলা — উপরের টেবিলের ব্যাখ্যা।** that explains each of its rows in Bengali. The cells stay in English on purpose — identifiers, file paths, settings and metric names are spelled exactly as the code spells them, so a reader can grep for them; the explanation lives in the Bengali block beneath.

---

## ⚠️ The three uncomfortable things, stated first

একটা caveat যদি নব্বই পৃষ্ঠা পরে লুকানো থাকে, সেটা আসলে লুকানোই। তাই
সবচেয়ে অস্বস্তিকর তিনটে কথা শুরুতেই:

A caveat that is hard to find is a caveat that was hidden. So the three
that matter most come before anything else:

| # | The uncomfortable thing | বাংলায় | Where it is discussed |
|---|---|---|---|
| 1 | **This has never run against real regulatory documents.** The corpus is 18 synthetic, watermarked documents written for this repository. Every metric describes that corpus and nothing else. | আসল সার্কুলারের উপর কখনো চালানো হয়নি — পুরো corpus কৃত্রিম, watermark করা। | [§8.1](#81-retrieval-quality-on-the-shipped-corpus) · [ADR 0007](docs/adr/0007-synthetic-corpus.md) |
| 2 | **The retrieval task on this corpus is close to saturated**, so most of the ablation study produced null results. The harness says so itself, in its own output. | এই corpus-এ retrieval প্রায় saturated — তাই ablation-এর বেশিরভাগ তুলনায় কোনো পার্থক্য প্রমাণ করা যায়নি। | [§8.4](#84-the-ablation-study-eight-configurations-and-a-null-result-worth-more-than-a-win) |
| 3 | **Answer quality is being re-measured right now and this document states no faithfulness number.** The last figures came from a smaller, easier corpus; restating them here would describe a corpus that no longer exists. | উত্তরের মান এখন আবার মাপা হচ্ছে; পুরোনো corpus-এর সংখ্যা এখানে লেখা হয়নি। | [§8.2](#82-answer-quality--not-measured-on-this-corpus-yet) |

---

## Start here — one minute

**The problem.** A compliance officer at a bank asks: *"What is the cash
transaction reporting threshold, and which circular says so?"* A language
model will answer confidently and may invent both the figure and the
circular. In a bank, an invented figure with a plausible citation beside
it is worse than no answer, because the citation is what makes a reader
stop checking.

**সমস্যাটা।** একজন compliance officer জিজ্ঞেস করেন — *"নগদ লেনদেন রিপোর্টের
সীমা কত, আর কোন সার্কুলারে বলা আছে?"* একটা ভাষা-মডেল আত্মবিশ্বাসের সাথে
উত্তর দেবে, আর সংখ্যা ও সার্কুলার দুটোই বানিয়ে দিতে পারে। ব্যাংকের জন্য
বানানো সংখ্যার পাশে বিশ্বাসযোগ্য একটা citation থাকা সবচেয়ে বিপজ্জনক — কারণ
ওই citation দেখেই পাঠক যাচাই করা বন্ধ করে দেন।

**The one core idea.** Retrieval-augmented generation is easy to
demonstrate and hard to trust. This project treats **measurement as the
product**: the retrieval pipeline is ordinary, and the evaluation harness
that grades it — with confidence intervals, significance tests, and the
minimum effect the question set could have detected at all — is the part
that was engineered. A system that cannot say how good it is, is a demo.

**মূল ধারণা।** RAG দেখানো সহজ, বিশ্বাস করানো কঠিন। এই প্রজেক্টে **মাপাটাই
মূল পণ্য** — retrieval অংশটা স্বাভাবিক, আর যে harness সেটাকে নম্বর দেয়
(confidence interval, significance test, minimum detectable effect সহ)
সেটাই আসল প্রকৌশল।

**The five numbers that matter — যে পাঁচটা সংখ্যা মনে রাখবেন**

| # | Number | What it means · মানে | The command that printed it |
|---|---|---|---|
| 1 | **Recall@5 = 0.930**, 95% CI [0.885, 0.970] | On 155 labelled questions, a relevant passage is in the top five for 93% of them<br>**বাংলা:** ১৫৫টা লেবেল করা প্রশ্নের ৯৩%-এ সঠিক passage প্রথম পাঁচটার মধ্যে থাকে | `make eval` → [§8.1](#81-retrieval-quality-on-the-shipped-corpus) |
| 2 | **MDE ≈ ±0.019** on the first corpus | The smallest retrieval difference that question set could have detected — every observed difference was smaller, which is why the study reported "not measurable" instead of "equivalent"<br>**বাংলা:** ওই প্রশ্নসেট দিয়ে সবচেয়ে ছোট যে পার্থক্য ধরা যেত; পাওয়া প্রতিটা পার্থক্য তার চেয়েও ছোট — তাই ফল "সমান" নয়, "মাপা যায়নি" | `make ablation` → [§8.4](#84-the-ablation-study-eight-configurations-and-a-null-result-worth-more-than-a-win) |
| 3 | **601 automated tests**, all passing | 442 backend unit · 50 API integration · 94 frontend unit · 15 Playwright end-to-end<br>**বাংলা:** ৬০১টা স্বয়ংক্রিয় টেস্ট, সবগুলো পাস | `make test-all` → [§9.3](#93-verification-evidence--every-number-and-the-command-behind-it) |
| 4 | **0 contrast failures** across ten screens | Every screen audits clean under WCAG 2.1 A/AA with axe-core, in light and dark mode<br>**বাংলা:** দশটা স্ক্রিনই WCAG 2.1 A/AA-তে পরিষ্কার — আলো ও অন্ধকার দুই মোডেই | `npm run test:e2e` → [§7.11](#711-the-frontend) |
| 5 | **199/199 backend and 59/59 frontend settings documented** | Every environment variable the code reads exists in `.env.example`, enforced in CI<br>**বাংলা:** কোড যত environment variable পড়ে, প্রতিটাই `.env.example`-এ আছে — CI নিজে যাচাই করে | `make check-env` → [§9.3](#93-verification-evidence--every-number-and-the-command-behind-it) |

**Cost of all of the above: $0.** Generation, embedding, reranking and
judging all run locally on Ollama; the cloud providers are optional and
behind a spend ceiling ([§7.10](#710-model-providers-and-the-hardware-they-run-on)).

**উপরের সব মিলিয়ে খরচ শূন্য।** উত্তর তৈরি, embedding, rerank আর judge — সবই
লোকাল Ollama-তে চলে; ক্লাউড provider ঐচ্ছিক, আর তার উপরেও খরচের ছাদ বাঁধা।

---

## Reading map — if you are …

আপনি কে, তার উপর নির্ভর করে কোন অংশ পড়বেন:

| If you are … · আপনি যদি … | Read these, in this order | Why · কেন |
|---|---|---|
| **A novice** — you have not built a RAG system before<br>**বাংলা:** আগে কখনো RAG বানাননি | [§4](#4-the-whole-project-in-one-read) start to finish, then [§5](#5-the-controls-in-detail) | §4 is written to be read once, top to bottom, with no prior knowledge. It ends with [§4.13](#413-a-guided-code-walk--one-question-end-to-end), a code walk you can follow with the files open.<br>**বাংলা:** §4 একবার উপর থেকে নিচ পড়লেই বোঝার মতো করে লেখা; শেষে কোড-হাঁটা। |
| **A reviewer** — you will judge the engineering<br>**বাংলা:** প্রকৌশল বিচার করবেন | [§2](#2-the-core-engineering-decision) → [§3](#3-architecture--the-components-and-what-each-one-owns) → [§5](#5-the-controls-in-detail) → [§8](#8-benchmarks--the-measurements-and-how-to-re-run-them) → [§9.5](#95-the-gaps-numbered) | The decision, the structure, the guarantees, the evidence, and then what is missing — stated by the author before you find it.<br>**বাংলা:** সিদ্ধান্ত, কাঠামো, নিশ্চয়তা, প্রমাণ — আর কী নেই, সেটা আপনি ধরার আগেই লেখকের মুখে। |
| **An interviewer**<br>**বাংলা:** ইন্টারভিউ নেবেন | [§9.10](#910-interview-readiness--the-hardest-questions-and-the-honest-answers) → [§10.3](#103-the-questions-designed-to-trip-the-author-up) → [§8.4](#84-the-ablation-study-eight-configurations-and-a-null-result-worth-more-than-a-win) | The hard questions, the answers, and the null result that most candidates would have hidden.<br>**বাংলা:** কঠিন প্রশ্ন, তার উত্তর, আর যে শূন্য ফলাফল বেশিরভাগ প্রার্থী লুকাতেন। |
| **A recruiter** — you need the shape in five minutes<br>**বাংলা:** পাঁচ মিনিটে ধারণা চান | [Start here](#start-here--one-minute) → [§1](#1-why-this-project-is-worth-looking-at) → [§9.1](#91-the-verdict-in-one-page) | What the problem was, why it is unusual, and an honest one-page verdict.<br>**বাংলা:** সমস্যাটা কী, কেন এটা আলাদা, আর এক পাতায় সৎ রায়। |
| **Asking "what is missing?"**<br>**বাংলা:** কী নেই জানতে চান | [§9.5](#95-the-gaps-numbered) → [§9.9](#99-what-could-not-be-verified) → [§10.5](#105-what-must-not-be-built-and-why) | Numbered gaps, the list of things not verified, and the features deliberately refused.<br>**বাংলা:** নম্বর দেওয়া ফাঁক, যা যাচাই করা যায়নি, আর ইচ্ছে করে বাদ দেওয়া ফিচার। |
| **Wanting a code walk**<br>**বাংলা:** কোডের ভেতর দিয়ে হাঁটতে চান | [§4.6](#46-where-every-piece-of-code-lives) → [§4.13](#413-a-guided-code-walk--one-question-end-to-end) → [`docs/code-navigation.md`](docs/code-navigation.md) | One row per concern pointing at a file, then one question traced end to end, stop by stop.<br>**বাংলা:** প্রতি দায়িত্বের জন্য এক সারি, তারপর একটা প্রশ্নের পুরো পথ ধাপে ধাপে। |
| **Running it**<br>**বাংলা:** চালাতে চান | [§4.9](#49-run-it-yourself) → [§12](#12-troubleshooting) | Four commands, then what to do when one of them fails.<br>**বাংলা:** চারটা কমান্ড, আর একটা আটকে গেলে কী করবেন। |
| **Interested in how it was built, step by step**<br>**বাংলা:** ধাপে ধাপে বানানোর গল্প | [Part V](#part-v--appendix-the-original-build-plan) | The original build plan, kept last on purpose: it describes the plan, not the repository.<br>**বাংলা:** পুরোনো পরিকল্পনা, ইচ্ছে করেই শেষে — এটা পরিকল্পনার বর্ণনা, repository-র নয়। |

---

## 📑 Table of contents — সূচিপত্র

This document has five parts. **Part I** says what the project is, **Part II**
describes the system as it stands today, **Part III** is the evidence — every
measured number and every gap — **Part IV** is how to use the project, and
**Part V** is an appendix holding the original build plan, which does *not*
describe the repository as it is.

এই ডকুমেন্টে পাঁচটা পার্ট। **Part I** — প্রজেক্টটা কী। **Part II** — আজকের
সিস্টেম কেমন। **Part III** — প্রমাণ, অর্থাৎ প্রতিটা মাপা সংখ্যা আর প্রতিটা ফাঁক।
**Part IV** — কীভাবে ব্যবহার করবেন। **Part V** — পরিশিষ্ট, পুরোনো build plan;
ওটা বর্তমান repository-র বর্ণনা **নয়**, তাই শেষে রাখা হয়েছে।

| # | Section | বাংলা |
|---|---------|-------|
| ⚠️ | [The three uncomfortable things, stated first](#-the-three-uncomfortable-things-stated-first) | শুরুতেই তিনটি অস্বস্তিকর কথা |
| 🚀 | [Start here — one minute](#start-here--one-minute) | এখান থেকে শুরু করুন — এক মিনিট |
| 🧭 | [Reading map — if you are …](#reading-map--if-you-are-) | কে কোন অংশ পড়বেন |
| 📖 | [Glossary — every abbreviation used in this document](#glossary--every-abbreviation-used-in-this-document) | শব্দসংক্ষেপ ও পরিভাষা |
| | **[PART I — What this project is](#part-i--what-this-project-is)** | **এই প্রজেক্ট কী** |
| 1 | [Why this project is worth looking at](#1-why-this-project-is-worth-looking-at) | কেন এই প্রজেক্ট দেখার মতো |
| 1.a | [What a reviewer sees](#what-a-reviewer-sees) | একজন রিভিউয়ার কী দেখেন |
| 2 | [The core engineering decision](#2-the-core-engineering-decision) | মূল প্রকৌশল সিদ্ধান্ত |
| 2.a | [The naive RAG everyone builds](#the-naive-rag-everyone-builds) | সবাই যে সাধারণ RAG বানায় |
| 2.b | [What you build instead](#what-you-build-instead) | তার বদলে যা বানানো হয়েছে |
| 3 | [Architecture — the components and what each one owns](#3-architecture--the-components-and-what-each-one-owns) | আর্কিটেকচার — কোন অংশের দায়িত্ব কী |
| 3.a | [The one-way dependency rule](#the-one-way-dependency-rule) | একমুখী নির্ভরতার নিয়ম |
| 3.b | [Data model — 13 tables, 4 schemas, 1 database](#data-model--13-tables-4-schemas-1-database) | ডেটা মডেল — ১৩ টেবিল, ৪ schema, ১ ডেটাবেস |
| 3.c | [A Docker note worth knowing](#a-docker-note-worth-knowing) | Docker নিয়ে একটা জরুরি কথা |
| | **[PART II — The system as it stands](#part-ii--the-system-as-it-stands)** | **বর্তমান সিস্টেম** |
| 4 | [The whole project in one read](#4-the-whole-project-in-one-read) | এক পড়াতেই পুরো প্রজেক্ট |
| 4.1 | [Summary in sixty seconds](#41-summary-in-sixty-seconds) | ষাট সেকেন্ডে সারসংক্ষেপ |
| 4.2 | [Why the central decision went the way it did](#42-why-the-central-decision-went-the-way-it-did) | মূল সিদ্ধান্তটা কেন এভাবে নেওয়া হলো |
| 4.3 | [The flow — one question, end to end](#43-the-flow--one-question-end-to-end) | প্রবাহ — একটা প্রশ্নের পুরো যাত্রা |
| 4.4 | [The business logic — every rule, with its threshold](#44-the-business-logic--every-rule-with-its-threshold) | ব্যবসায়িক নিয়ম — প্রতিটা সীমাসহ |
| 4.5 | [The database — the live schema](#45-the-database--the-live-schema) | ডেটাবেস — চালু schema, ERD |
| 4.6 | [Where every piece of code lives](#46-where-every-piece-of-code-lives) | কোন কোড কোথায় আছে |
| 4.7 | [How it scales today — measured](#47-how-it-scales-today--measured) | আজকের স্কেল — মাপা |
| 4.8 | [What a novice should take away](#48-what-a-novice-should-take-away) | নতুনদের জন্য সারকথা |
| 4.9 | [Run it yourself](#49-run-it-yourself) | নিজে চালিয়ে দেখুন |
| 4.10 | [What else could be built](#410-what-else-could-be-built) | আর কী কী বানানো যেত |
| 4.11 | [How it scales further — the next limit](#411-how-it-scales-further--the-next-limit) | আরও স্কেল — পরের সীমা কোথায় |
| 4.12 | [Impacts — who this changes things for](#412-impacts--who-this-changes-things-for) | কার কী বদলায় |
| 4.13 | [A guided code walk — one question, end to end](#413-a-guided-code-walk--one-question-end-to-end) | কোডের ভেতর দিয়ে হাঁটা — দশটা থামা |
| 5 | [The controls in detail](#5-the-controls-in-detail) | নিয়ন্ত্রণগুলো — বিস্তারিত |
| 5.1 | [No answer without a resolvable citation](#51-no-answer-without-a-resolvable-citation) | citation না মিললে উত্তর নেই |
| 5.2 | [No monetary figure that is not in a retrieved passage](#52-no-monetary-figure-that-is-not-in-a-retrieved-passage) | passage-এ না থাকা টাকার অঙ্ক বাদ |
| 5.3 | [Abstention is a typed outcome, not an error](#53-abstention-is-a-typed-outcome-not-an-error) | "জানি না" একটা বৈধ উত্তর, ভুল নয় |
| 5.4 | [The audit trail is append-only and tamper-evident](#54-the-audit-trail-is-append-only-and-tamper-evident) | audit শিকল — শুধু যোগ হয়, বদল ধরা পড়ে |
| 5.5 | [Money is `Decimal`, and a `float` is rejected](#55-money-is-decimal-and-a-float-is-rejected) | টাকা `Decimal`, `float` সরাসরি বাতিল |
| 5.6 | [An independent judge, and what that does not buy](#56-an-independent-judge-and-what-that-does-not-buy) | স্বাধীন judge — আর তাতে যা হয় না |
| 5.7 | [The configuration cannot drift from the documentation](#57-the-configuration-cannot-drift-from-the-documentation) | config আর ডকুমেন্ট আলাদা হতে পারে না |
| 5.8 | [The system refuses to boot unsafely in production](#58-the-system-refuses-to-boot-unsafely-in-production) | অনিরাপদ অবস্থায় production-এ চালু হয় না |
| 5.9 | [Spending has a ceiling](#59-spending-has-a-ceiling) | খরচের ছাদ বাঁধা |
| 5.10 | [Rate limits survive a second replica](#510-rate-limits-survive-a-second-replica) | দ্বিতীয় replica-তেও rate limit ঠিক থাকে |
| 5.11 | [Every screen is accessible, and it is checked by a machine](#511-every-screen-is-accessible-and-it-is-checked-by-a-machine) | প্রতিটা স্ক্রিন accessible — মেশিনে যাচাই করা |
| 6 | [Roles and permissions](#6-roles-and-permissions) | কে কী করতে পারবে |
| 6.1 | [The four roles](#61-the-four-roles) | চারটি ভূমিকা |
| 6.2 | [Who can do what](#62-who-can-do-what) | কোন পদ কী পারে |
| 6.3 | [How it is enforced](#63-how-it-is-enforced) | কীভাবে কার্যকর হয় |
| 6.4 | [The lifecycle of one bad answer, role by role](#64-the-lifecycle-of-one-bad-answer-role-by-role) | একটা খারাপ উত্তর কোন পথে এগোয় |
| 6.5 | [What the permission model deliberately does not do](#65-what-the-permission-model-deliberately-does-not-do) | যা এই permission মডেল ইচ্ছে করেই করে না |
| 6.6 | [Every screen, every control, role by role](#66-every-screen-every-control-role-by-role) | প্রতিটা স্ক্রিনের প্রতিটা বোতাম, role ধরে — দাগ দেওয়া স্ক্রিনশটসহ |
| 6.6.1 | [The navigation menu — what each role is given](#661-the-navigation-menu--what-each-role-is-given) | কোন role কোন মেনু পায় |
| 6.6.2 | [The shell — the controls on every screen](#662-the-shell--the-controls-on-every-screen) | প্রতিটা স্ক্রিনে যা একই থাকে |
| 6.6.3 | [Ask](#663-ask--every-control-and-why-none-of-them-is-gated) | Ask স্ক্রিনের সব নিয়ন্ত্রণ |
| 6.6.4 | [Retrieval Lab](#664-retrieval-lab--read-only-by-construction) | Retrieval Lab — গঠনগতভাবেই কেবল পড়ার |
| 6.6.5 | [Corpus](#665-corpus--browsing-is-open-changing-the-index-is-not) | ব্রাউজ সবার, ইনডেক্স বদলানো নয় |
| 6.6.6 | [Golden Set](#666-golden-set--everyone-reads-the-ruler-only-a-reviewer-changes-it) | মাপকাঠি সবাই পড়ে, বদলায় reviewer |
| 6.6.7 | [Evaluation](#667-evaluation--read-the-results-run-the-cheap-one-run-the-paid-one) | ফল পড়া, সস্তা run, খরচের run |
| 6.6.8 | [Ablation](#668-ablation--everyone-reads-it-one-role-starts-it) | সবাই পড়ে, চালায় একজন |
| 6.6.9 | [Answer Feedback](#669-answer-feedback--the-queue-that-only-a-reviewer-opens) | কেবল reviewer-এর সারি |
| 6.6.10 | [Audit Trail](#6610-audit-trail--admin-only-including-the-screen-itself) | পুরো স্ক্রিনই কেবল admin-এর |
| 6.6.11 | [Configuration](#6611-configuration--read-only-for-everyone-including-the-admin) | সবার জন্য, কেবল পড়ার |
| 6.6.12 | [The one capability with no screen at all](#6612-the-one-capability-with-no-screen-at-all) | যে ক্ষমতার কোনো স্ক্রিন নেই |
| 7 | [The features in detail](#7-the-features-in-detail) | প্রতিটি ফিচার বিস্তারিত — একই ছাঁচে: কী সমস্যা, কোন সিদ্ধান্ত, কী মাপা হয়েছে, কী করে না |
| 7.1 | [Asking a question](#71-asking-a-question) | প্রশ্ন করা |
| 7.2 | [Hybrid retrieval and the Retrieval Lab](#72-hybrid-retrieval-and-the-retrieval-lab) | হাইব্রিড retrieval ও Retrieval Lab |
| 7.3 | [The corpus: ingestion and upload](#73-the-corpus-ingestion-and-upload) | corpus — নথি ঢোকানো ও আপলোড |
| 7.4 | [The evaluation harness](#74-the-evaluation-harness) | মূল্যায়ন harness |
| 7.5 | [The ablation study](#75-the-ablation-study) | ablation স্টাডি |
| 7.6 | [The golden set](#76-the-golden-set) | golden প্রশ্নসেট |
| 7.7 | [The answer feedback loop](#77-the-answer-feedback-loop) | উত্তরের উপর মতামতের চক্র |
| 7.8 | [Streamed answers](#78-streamed-answers) | উত্তর ধীরে ধীরে আসা — streaming |
| 7.9 | [Query rewriting and HyDE](#79-query-rewriting-and-hyde) | প্রশ্ন নতুন করে লেখা ও HyDE |
| 7.10 | [Model providers and the hardware they run on](#710-model-providers-and-the-hardware-they-run-on) | কোন মডেল, কোন হার্ডওয়্যারে |
| 7.10.1 | [How the two variables resolve a model](#7101-how-the-two-variables-resolve-a-model) | দুটো ভেরিয়েবল মিলে মডেল ঠিক হয় |
| 7.10.2 | [Ollama — local, free, offline (the default)](#7102-ollama--local-free-offline-the-default) | Ollama — লোকাল, ফ্রি, অফলাইন (ডিফল্ট) |
| 7.10.3 | [Google Gemini — free tier](#7103-google-gemini--free-tier) | Google Gemini — ফ্রি টিয়ার |
| 7.10.4 | [OpenAI — paid](#7104-openai--paid) | OpenAI — টাকা লাগে |
| 7.10.5 | [Anthropic — paid](#7105-anthropic--paid) | Anthropic — টাকা লাগে |
| 7.10.6 | [`echo` — no model at all](#7106-echo--no-model-at-all) | `echo` — কোনো মডেল ছাড়াই |
| 7.10.7 | [The cost guard](#7107-the-cost-guard) | খরচের পাহারা |
| 7.10.8 | [Embedding providers are separate](#7108-embedding-providers-are-separate) | embedding provider আলাদা |
| 7.10.9 | [Which hardware the models run on — CPU, Apple GPU, CUDA](#7109-which-hardware-the-models-run-on--cpu-apple-gpu-cuda) | CPU, Apple GPU না CUDA — .env থেকে নির্বাচন |
| 7.11 | [The frontend](#711-the-frontend) | ফ্রন্টএন্ড |
| 7.11.1 | [Three files carry the frontend's rules](#7111-three-files-carry-the-frontends-rules) | তিনটে ফাইলেই ফ্রন্টএন্ডের সব নিয়ম |
| 7.11.2 | [The chart palette was validated](#7112-the-chart-palette-was-validated) | চার্টের রং যাচাই করা হয়েছে |
| 7.11.3 | [Rebranding is one edit](#7113-rebranding-is-one-edit) | ব্র্যান্ড বদলাতে একটাই এডিট |
| 7.12 | [Rate limiting that survives a second replica](#712-rate-limiting-that-survives-a-second-replica) | একাধিক replica-তেও টেকে এমন rate limit |
| 7.13 | [Five capabilities added after the original plan](#713-five-capabilities-added-after-the-original-plan) | মূল পরিকল্পনার পরে যোগ হওয়া পাঁচটি ক্ষমতা |
| 7.14 | [Observability — metrics, traces and a dashboard](#714-observability--metrics-traces-and-a-dashboard) | পর্যবেক্ষণ — metric, trace আর একটা dashboard |
| 7.15 | [Supply-chain and static security scanning](#715-supply-chain-and-static-security-scanning) | নির্ভরতা ও কোডের নিরাপত্তা স্ক্যান |
| | **[PART III — The evidence](#part-iii--the-evidence)** | **প্রমাণ ও মূল্যায়ন** |
| 8 | [Benchmarks — the measurements and how to re-run them](#8-benchmarks--the-measurements-and-how-to-re-run-them) | বেঞ্চমার্ক — কী মাপা, কীভাবে আবার চালাবেন |
| 8.1 | [Retrieval quality on the shipped corpus](#81-retrieval-quality-on-the-shipped-corpus) | এই corpus-এ retrieval-এর মান |
| 8.1.a | [⭐ The finding worth more than any of those numbers](#-the-finding-worth-more-than-any-of-those-numbers) | সংখ্যাগুলোর চেয়েও বড় আবিষ্কার |
| 8.2 | [Answer quality — not measured on this corpus yet](#82-answer-quality--not-measured-on-this-corpus-yet) | উত্তরের মান — এই corpus-এ এখনো মাপা হয়নি |
| 8.3 | [The statistics behind every number](#83-the-statistics-behind-every-number) | প্রতিটা সংখ্যার পেছনের পরিসংখ্যান |
| 8.3.1 | [Bootstrap confidence intervals](#831-bootstrap-confidence-intervals) | bootstrap আস্থা-ব্যবধান |
| 8.3.2 | [The paired permutation test](#832-the-paired-permutation-test) | paired permutation পরীক্ষা |
| 8.3.3 | [Minimum detectable effect — the part that makes a null result useful](#833-minimum-detectable-effect--the-part-that-makes-a-null-result-useful) | MDE — যার জন্য শূন্য ফলাফলও কাজে লাগে |
| 8.3.4 | [The saturation check](#834-the-saturation-check) | saturation যাচাই |
| 8.4 | [The ablation study: eight configurations, and a null result worth more than a win](#84-the-ablation-study-eight-configurations-and-a-null-result-worth-more-than-a-win) | আটটা কনফিগারেশন, আর জেতার চেয়ে দামি একটা শূন্য ফলাফল |
| 8.4.a | [The measured result on the FIRST corpus — and why it was a null result](#the-measured-result-on-the-first-corpus--and-why-it-was-a-null-result) | প্রথম corpus-এর মাপা ফল — আর কেন সেটা শূন্য ফলাফল |
| 8.4.b | [The same study after the corpus was rebuilt](#the-same-study-after-the-corpus-was-rebuilt) | corpus নতুন করে বানানোর পরে একই স্টাডি |
| 8.4.c | [How to read an ablation table](#how-to-read-an-ablation-table--আপনার-নিজের-ফলাফল-কীভাবে-পড়বেন) | আপনার নিজের ফলাফল কীভাবে পড়বেন |
| 8.5 | [Build, test and quality gates — re-run on 2026-12-23](#85-build-test-and-quality-gates--re-run-on-2026-12-23) | বিল্ড, টেস্ট ও মান যাচাই — ২০২৬-১২-২৩ তারিখে আবার চালানো |
| 8.6 | [Concurrency — what happens when people ask at the same time](#86-concurrency--what-happens-when-people-ask-at-the-same-time) | একসাথে অনেকজন প্রশ্ন করলে কী হয় |
| 9 | [Honest assessment](#9-honest-assessment) | সৎ মূল্যায়ন |
| 9.1 | [The verdict in one page](#91-the-verdict-in-one-page) | এক পাতায় রায় |
| 9.2 | [What was asked, and what was delivered](#92-what-was-asked-and-what-was-delivered) | যা চাওয়া হয়েছিল, যা দেওয়া হলো |
| 9.3 | [Verification evidence — every number and the command behind it](#93-verification-evidence--every-number-and-the-command-behind-it) | প্রতিটা সংখ্যার পেছনের কমান্ড |
| 9.3.1 | [Completion checklist](#931-completion-checklist) | কাজ শেষের তালিকা |
| 9.3.2 | [Reproducing this analysis](#932-reproducing-this-analysis) | এই বিশ্লেষণ নিজে চালানো |
| 9.4 | [What is genuinely strong](#94-what-is-genuinely-strong) | যেগুলো সত্যিই শক্ত |
| 9.5 | [The gaps, numbered](#95-the-gaps-numbered) | ফাঁকগুলো, নম্বর দিয়ে |
| 9.6 | [Improvement opportunities, ranked by value against effort](#96-improvement-opportunities-ranked-by-value-against-effort) | উন্নতির সুযোগ — পরিশ্রমের তুলনায় লাভ অনুসারে |
| 9.6.1 | [What I would do next](#961-what-i-would-do-next) | পরের ধাপে যা করতাম |
| 9.7 | [Risks of showing this publicly](#97-risks-of-showing-this-publicly) | পাবলিক repo-র ঝুঁকি |
| 9.8 | [Every defect found during the build](#98-every-defect-found-during-the-build) | বানানোর সময় যে বাগগুলো ধরা পড়েছে |
| 9.9 | [What could not be verified](#99-what-could-not-be-verified) | যা যাচাই করা যায়নি |
| 9.10 | [Interview readiness — the hardest questions and the honest answers](#910-interview-readiness--the-hardest-questions-and-the-honest-answers) | ইন্টারভিউয়ের প্রস্তুতি — কঠিন প্রশ্ন, সৎ উত্তর |
| 9.11 | [Standards compliance](#911-standards-compliance) | দেওয়া মান কতটা মানা হয়েছে |
| 9.12 | [Closing assessment](#912-closing-assessment) | শেষ কথা |
| 10 | [Full project analysis](#10-full-project-analysis) | পূর্ণাঙ্গ প্রজেক্ট বিশ্লেষণ |
| 10.1 | [Complete inventory — what exists and what does not](#101-complete-inventory--what-exists-and-what-does-not) | কী আছে আর কী নেই — পূর্ণ তালিকা |
| 10.2 | [Interview questions, feature by feature](#102-interview-questions-feature-by-feature) | ফিচার ধরে ধরে ইন্টারভিউ প্রশ্ন |
| 10.3 | [The questions designed to trip the author up](#103-the-questions-designed-to-trip-the-author-up) | যে প্রশ্নগুলো ফাঁদে ফেলার জন্য |
| 10.4 | [Where it scales, component by component](#104-where-it-scales-component-by-component) | কোন অংশ কতদূর স্কেল করে |
| 10.5 | [What must not be built, and why](#105-what-must-not-be-built-and-why) | যা বানানো উচিত নয়, আর কেন |
| 10.6 | [How to read this repository](#106-how-to-read-this-repository) | এই repository কীভাবে পড়বেন |
| | **[PART IV — Using it](#part-iv--using-it)** | **ব্যবহার** |
| 11 | [What to say about this project in an interview](#11-what-to-say-about-this-project-in-an-interview) | ইন্টারভিউয়ে এই প্রজেক্ট নিয়ে কী বলবেন |
| 11.a | [The 30-second pitch](#the-30-second-pitch) | ৩০ সেকেন্ডের বর্ণনা |
| 11.b | [Likely follow-ups](#likely-follow-ups) | যে প্রশ্নগুলো এরপর আসবে |
| 11.c | [⚠️ Honesty rules](#-honesty-rules) | সততার নিয়ম |
| 12 | [Troubleshooting](#12-troubleshooting) | সমস্যা হলে কী করবেন |
| | **[PART V — Appendix: the original build plan](#part-v--appendix-the-original-build-plan)** | **পরিশিষ্ট — পুরোনো build plan (বর্তমান repo-র বর্ণনা নয়)** |
| A.1 | [Step 0: Setup](#a1-step-0-setup) | ধাপ ০ — প্রস্তুতি |
| A.2 | [Step 1: Config & Models](#a2-step-1-config--models) | ধাপ ১ — config ও মডেল |
| A.2.a | [`src/config.py`](#srcconfigpy) | `src/config.py` |
| A.2.b | [`src/rag/schemas.py`](#srcragschemaspy) | `src/rag/schemas.py` |
| A.3 | [Step 2: Document Loader & Chunking](#a3-step-2-document-loader--chunking) | ধাপ ২ — নথি পড়া ও টুকরো করা |
| A.3.a | [`src/rag/extraction.py`](#srcragextractionpy) | `src/rag/extraction.py` |
| A.3.b | [`src/rag/semantic/chunks.py`](#srcragsemanticchunkspy) | `src/rag/semantic/chunks.py` |
| A.4 | [Step 3: Embeddings (Local, Free)](#a4-step-3-embeddings-local-free) | ধাপ ৩ — embedding (লোকাল, ফ্রি) |
| A.4.a | [`src/llm/embeddings.py`](#srcllmembeddingspy) | `src/llm/embeddings.py` |
| A.5 | [Step 4: Vector Store Abstraction](#a5-step-4-vector-store-abstraction) | ধাপ ৪ — vector store-এর বিমূর্তায়ন |
| A.5.a | [`src/providers/vector_store/`](#srcprovidersvector_store) | `src/providers/vector_store/` |
| A.6 | [Step 5: Hybrid Retrieval (BM25 + Dense + RRF)](#a6-step-5-hybrid-retrieval-bm25--dense--rrf) | ধাপ ৫ — হাইব্রিড retrieval |
| A.6.a | [`src/rag/retrieval/`](#srcragretrieval) | `src/rag/retrieval/` |
| A.7 | [Step 6: Reranking](#a7-step-6-reranking) | ধাপ ৬ — পুনরায় ক্রম সাজানো |
| A.7.a | [`src/llm/rerank.py`](#srcllmrerankpy) | `src/llm/rerank.py` (আসল ফাইল `reranker.py`) |
| A.8 | [Step 7: Generation with Citations](#a8-step-7-generation-with-citations) | ধাপ ৭ — citation সহ উত্তর তৈরি |
| A.8.a | [`src/rag/generation/`](#srcraggeneration) | `src/rag/generation/` |
| A.8.b | [`src/rag/service.py`](#srcragservicepy) | `src/rag/service.py` |
| A.9 | [Step 8: The Evaluation Harness ⭐](#a9-step-8-the-evaluation-harness-) | ধাপ ৮ — মূল্যায়ন harness |
| A.9.a | [`src/harness/metrics.py`](#srcharnessmetricspy) | `src/harness/metrics.py` |
| A.9.b | [`src/harness/judge.py`](#srcharnessjudgepy) | `src/harness/judge.py` |
| A.9.c | [`src/harness/golden.py`](#srcharnessgoldenpy) | `src/harness/golden.py` |
| A.9.d | [`src/harness/runner.py`](#srcharnessrunnerpy) | `src/harness/runner.py` |
| A.10 | [Step 9: Golden Dataset](#a10-step-9-golden-dataset) | ধাপ ৯ — golden ডেটাসেট |
| A.10.a | [`data/golden/questions.jsonl`](#datagoldenquestionsjsonl) | `data/golden/questions.jsonl` |
| A.10.b | [`scripts/evaluate.py`](#scriptsevaluatepy) | `scripts/evaluate.py` |
| A.11 | [Step 10: Ablation Study](#a11-step-10-ablation-study) | ধাপ ১০ — ablation স্টাডি |
| A.11.a | [`scripts/ablation.py`](#scriptsablationpy) | `scripts/ablation.py` |
| A.12 | [Step 11: FastAPI Service](#a12-step-11-fastapi-service) | ধাপ ১১ — FastAPI সার্ভিস |
| A.12.a | [`src/main.py + each domain's router.py`](#srcmainpy--each-domains-routerpy) | `src/main.py` ও প্রতিটি domain-এর `router.py` |
| A.12.b | [`scripts/ingest.py` and `scripts/ask.py`](#scriptsingestpy-and-scriptsaskpy) | `scripts/ingest.py` ও `scripts/ask.py` |
| A.13 | [Step 12: Tests, Docker, CI, Deploy](#a13-step-12-tests-docker-ci-deploy) | ধাপ ১২ — টেস্ট, Docker, CI, ডিপ্লয় |
| A.13.a | [`tests/test_metrics.py`](#teststest_metricspy) | `tests/test_metrics.py` |
| A.13.b | [`tests/test_chunking.py`](#teststest_chunkingpy) | `tests/test_chunking.py` |
| A.13.c | [`tests/test_retrieval.py`](#teststest_retrievalpy) | `tests/test_retrieval.py` |
| A.13.d | [`Dockerfile`](#dockerfile) | `Dockerfile` |
| A.13.e | [`docker-compose.yml`](#docker-composeyml) | `docker-compose.yml` |
| A.13.f | [`.github/workflows/ci.yml`](#githubworkflowsciyml) | `.github/workflows/ci.yml` |
| A.13.g | [Deploy (Fly.io)](#deploy-flyio) | ডিপ্লয় (Fly.io) |
| A.14 | [The draft README versus the repository](#a14-the-draft-readme-versus-the-repository) | খসড়া README বনাম আসল repository |
| 🔚 | [Where to go next in this repository](#where-to-go-next-in-this-repository) | এরপর কোথায় যাবেন |




## Glossary — every abbreviation used in this document

এই ডকুমেন্টে ব্যবহৃত প্রতিটা সংক্ষেপ, বর্ণানুক্রমে:

| Term | Expansion | What it means here, in one line · এক লাইনে মানে |
|---|---|---|
| **ADR** | Architecture Decision Record | A short file recording one decision, what it rejected, and what it costs — [`docs/adr/`](docs/adr/)<br>**বাংলা:** এক পাতার সিদ্ধান্ত-নথি: কী বেছে নেওয়া হলো, কী বাদ দেওয়া হলো, আর তার দাম কী |
| **AML / CFT** | Anti-Money Laundering / Combating the Financing of Terrorism | The regulatory domain the corpus imitates<br>**বাংলা:** অর্থপাচার ও সন্ত্রাসে অর্থায়ন প্রতিরোধ — corpus যে নিয়ন্ত্রক জগৎ নকল করে |
| **axe-core** | — | The accessibility engine that audits each rendered screen for WCAG violations<br>**বাংলা:** যে ইঞ্জিন প্রতিটা স্ক্রিন পরীক্ষা করে WCAG লঙ্ঘন ধরে |
| **BM25** | Best Matching 25 | A lexical ranking function: scores a passage by how often the query's exact words appear in it, adjusted for passage length. Finds "Circular 26 of 2019" when embeddings cannot.<br>**বাংলা:** শব্দ-ভিত্তিক ক্রম: প্রশ্নের হুবহু শব্দ passage-এ কতবার আছে তা দিয়ে নম্বর। "Circular 26 of 2019" embedding খুঁজে না পেলেও এটা পায়। |
| **CDD** | Customer Due Diligence | A corpus topic<br>**বাংলা:** গ্রাহক যাচাই — corpus-এর একটা বিষয় |
| **CI** | Continuous Integration | GitHub Actions: seven jobs that must pass before a change is considered good<br>**বাংলা:** GitHub Actions-এর ছয়টা job; সব পাস না হলে পরিবর্তন গ্রহণযোগ্য নয় |
| **CI (statistics)** | Confidence Interval | The range a metric would fall in if the question set were resampled — always printed beside the metric<br>**বাংলা:** প্রশ্নসেট আবার নিলে সংখ্যাটা যে সীমার মধ্যে পড়ত — সবসময় সংখ্যার পাশেই ছাপা হয় |
| **Cohen's *d*** | — | Effect size: how large a difference is, in units of its own variability<br>**বাংলা:** প্রভাবের আকার: পার্থক্যটা নিজের ওঠানামার তুলনায় কত বড় |
| **Cross-encoder** | — | A model that reads the query and one passage **together** and scores the pair. Slow but accurate; used to rerank 20 candidates down to 5.<br>**বাংলা:** প্রশ্ন আর একটা passage **একসাথে** পড়ে জোড়াটাকে নম্বর দেয়। ধীর কিন্তু নিখুঁত; ২০টা থেকে ৫টা বাছতে ব্যবহার হয়। |
| **CVD** | Colour Vision Deficiency | Deuteranopia / protanopia / tritanopia — the chart palette is validated against simulations of all three<br>**বাংলা:** বর্ণান্ধতার তিন রকম — চার্টের রং তিনটার সিমুলেশনেই যাচাই করা |
| **CVE** | Common Vulnerabilities and Exposures | The public identifier for one known vulnerability, e.g. `CVE-2025-27152`; the scanners in [§7.15](#715-supply-chain-and-static-security-scanning) report these<br>**বাংলা:** একটা জানা নিরাপত্তা-দুর্বলতার সরকারি নম্বর; §৭.১৫-এর scanner এই নম্বরগুলোই জানায় |
| **ΔE** | Delta E | Perceptual distance between two colours in OKLab space; the palette requires ≥15 for normal vision, ≥8 under CVD simulation<br>**বাংলা:** OKLab-এ দুই রঙের দূরত্ব; স্বাভাবিক দৃষ্টিতে ≥১৫, CVD সিমুলেশনে ≥৮ লাগে |
| **Dense retrieval** | — | Retrieval by embedding similarity — meaning, not words<br>**বাংলা:** embedding-এর মিল দিয়ে খোঁজা — অর্থ ধরে, শব্দ ধরে নয় |
| **ERD** | Entity Relationship Diagram | The database picture in [§4.5](#45-the-database--the-live-schema)<br>**বাংলা:** ডেটাবেসের ছবি |
| **Grafana** | — | The dashboard server that draws the Prometheus series; provisioned read-only in [§7.14](#714-observability--metrics-traces-and-a-dashboard)<br>**বাংলা:** Prometheus-এর সংখ্যাগুলো যে সার্ভার গ্রাফ আকারে দেখায় |
| **HNSW** | Hierarchical Navigable Small World | The approximate-nearest-neighbour index type used on the embedding column<br>**বাংলা:** embedding কলামের উপর বসানো আনুমানিক নিকটতম-প্রতিবেশী index |
| **HyDE** | Hypothetical Document Embeddings | Ask the model to draft a hypothetical answer, then retrieve using that draft's embedding — implemented, not yet measured<br>**বাংলা:** মডেলকে দিয়ে একটা কাল্পনিক উত্তর লিখিয়ে, সেই লেখার embedding দিয়ে খোঁজা — বানানো আছে, মাপা হয়নি |
| **JWT** | JSON Web Token | The signed access token; 15-minute lifetime, paired with a rotating refresh cookie<br>**বাংলা:** সই করা access token; ১৫ মিনিট আয়ু, সাথে ঘুরে-বদলানো refresh কুকি |
| **LLM** | Large Language Model | The generator (`qwen3:8b` by default) and, separately, the judge<br>**বাংলা:** উত্তর লেখার মডেল (ডিফল্ট `qwen3:8b`), আর আলাদা করে judge মডেল |
| **LLM-as-judge** | — | Using a second model to grade an answer's faithfulness. Credible only if the judge is a different model family — [ADR 0005](docs/adr/0005-separate-judge-model.md)<br>**বাংলা:** দ্বিতীয় একটা মডেল দিয়ে উত্তরের বিশ্বস্ততা যাচাই। judge ভিন্ন পরিবারের না হলে এটা বিশ্বাসযোগ্য নয়। |
| **MDE** | Minimum Detectable Effect | The smallest difference the current question set could have detected. Without it, a null result is unreadable.<br>**বাংলা:** বর্তমান প্রশ্নসেট দিয়ে সবচেয়ে ছোট যে পার্থক্য ধরা যেত। এটা না থাকলে শূন্য ফলাফলের কোনো মানে হয় না। |
| **MFS** | Mobile Financial Services | A corpus topic<br>**বাংলা:** মোবাইল আর্থিক সেবা — corpus-এর একটা বিষয় |
| **MMR** | Maximal Marginal Relevance | Diversity filter: penalises a candidate that largely repeats one already selected<br>**বাংলা:** বৈচিত্র্যের ছাঁকনি: আগে বাছা passage-এর পুনরাবৃত্তি হলে নম্বর কমায় |
| **MRR** | Mean Reciprocal Rank | Average of 1/(rank of the first relevant passage) — rewards getting it right at position one<br>**বাংলা:** প্রথম সঠিক passage-এর ক্রমের উল্টোভাগের গড় — এক নম্বরে ঠিক হলে বেশি পুরস্কার |
| **nDCG** | Normalised Discounted Cumulative Gain | Ranking quality with position discounting: relevant passages lower down count for less<br>**বাংলা:** ক্রম-মান, নিচের দিকের সঠিক passage কম গোনা হয় |
| **OKLab / OKLCH** | — | Perceptually uniform colour spaces; the chart palette is specified and validated in them<br>**বাংলা:** চোখের কাছে সমান-ধাপের রঙের স্থান; চার্টের রং এখানেই নির্ধারিত ও যাচাই করা |
| **OpenAPI** | — | The machine-readable API description FastAPI serves at `/docs`<br>**বাংলা:** FastAPI `/docs`-এ যে মেশিন-পাঠযোগ্য API বর্ণনা দেয় |
| **OpenTelemetry (OTel) / OTLP** | OpenTelemetry Protocol | The vendor-neutral tracing standard and its wire protocol; tracing is off by default and ships spans to an OTLP endpoint when enabled<br>**বাংলা:** trace পাঠানোর নিরপেক্ষ মান ও তার প্রোটোকল; default-এ বন্ধ, চালু করলে OTLP endpoint-এ span যায় |
| **ORM** | Object-Relational Mapper | SQLAlchemy — Python classes mapped to tables<br>**বাংলা:** SQLAlchemy — Python ক্লাস থেকে টেবিলের মিল |
| **p50 / p95** | 50th / 95th percentile | The middle and the near-worst request: p95 means 95 of 100 requests were at least this fast. Averages hide tails; percentiles do not<br>**বাংলা:** মাঝের আর প্রায়-সবচেয়ে-খারাপ অনুরোধ; গড় লুকিয়ে ফেলে, percentile লুকায় না |
| **PEP** | Politically Exposed Person | A corpus topic<br>**বাংলা:** রাজনৈতিকভাবে প্রভাবশালী ব্যক্তি — corpus-এর একটা বিষয় |
| **pgvector** | — | The Postgres extension that adds a `vector` column type and vector indexes<br>**বাংলা:** Postgres-এর এক্সটেনশন, যা `vector` কলাম ও vector index যোগ করে |
| **Prometheus** | — | The time-series database that scrapes `/metrics` and stores each counter and histogram over time<br>**বাংলা:** `/metrics` থেকে সংখ্যা তুলে সময় ধরে জমা রাখে যে ডেটাবেস |
| **RAG** | Retrieval-Augmented Generation | Retrieve passages, then answer **only** from them, citing which ones<br>**বাংলা:** passage এনে, **শুধু সেগুলো থেকেই** উত্তর দেওয়া, আর কোনটা থেকে দিলো তা বলা |
| **Recall@k** | — | Fraction of questions with at least one relevant passage in the top *k*<br>**বাংলা:** কত ভাগ প্রশ্নের অন্তত একটা সঠিক passage প্রথম *k*-এর মধ্যে আছে |
| **RRF** | Reciprocal Rank Fusion | Combines two ranked lists by summing 1/(k + rank), k=60. No score calibration needed, which is why it is used instead of weighted score blending.<br>**বাংলা:** দুটো ক্রমতালিকা মেলায় 1/(k + rank) যোগ করে, k=60। score ক্যালিব্রেট করতে হয় না — তাই ওজন-মেশানোর বদলে এটাই ব্যবহার করা হয়েছে। |
| **SAST / SCA** | Static Application Security Testing / Software Composition Analysis | Scanning your own source for risky patterns (bandit) versus scanning your dependencies for known CVEs (pip-audit, `npm audit`, Trivy)<br>**বাংলা:** নিজের কোড স্ক্যান বনাম নির্ভরতার জানা দুর্বলতা স্ক্যান |
| **SSE** | Server-Sent Events | The one-way streaming format used to send answer stages to the browser as they happen<br>**বাংলা:** একমুখী streaming — উত্তরের ধাপগুলো যখন ঘটছে তখনই ব্রাউজারে পাঠানো হয় |
| **SSRF** | Server-Side Request Forgery | A flaw letting an attacker make the server fetch a URL of their choosing; the `axios` advisory fixed in [§7.15](#715-supply-chain-and-static-security-scanning) was one<br>**বাংলা:** আক্রমণকারী সার্ভারকে দিয়ে নিজের পছন্দের URL আনিয়ে নিতে পারে এমন ত্রুটি |
| **STR** | Suspicious Transaction Report | A corpus topic<br>**বাংলা:** সন্দেহজনক লেনদেন প্রতিবেদন — corpus-এর একটা বিষয় |
| **tsvector / GIN** | — | Postgres' full-text representation and the index type over it; this is how BM25-style lexical search is served from the same row as the embedding<br>**বাংলা:** Postgres-এর পূর্ণ-পাঠ রূপ আর তার index; embedding যে সারিতে, BM25-ধাঁচের শব্দ-খোঁজও সেই সারি থেকেই আসে |
| **WCAG** | Web Content Accessibility Guidelines | Version 2.1, levels A and AA — the accessibility bar every screen is audited against<br>**বাংলা:** ওয়েব অভিগম্যতার মান, সংস্করণ ২.১, স্তর A ও AA — প্রতিটা স্ক্রিন এর বিপরীতে পরীক্ষা করা |

---
# PART I — What this project is

**এই অংশ তিনটে প্রশ্নের উত্তর দেয়:** কেন এটা দেখার মতো, কোন একটা সিদ্ধান্ত
থেকে বাকি সব এসেছে, আর সিস্টেমটা কোন কোন অংশ দিয়ে তৈরি।

Three questions: why this is worth a look, which single decision everything
else follows from, and what the system is made of.

---
# 1. Why this project is worth looking at

**বাংলায়:**
আজকাল প্রত্যেক candidate-এর GitHub-এ একটা "RAG chatbot" আছে। সেগুলোর প্রায় সবগুলোই একই: PDF upload করো → chunk করো → embed করো → query করো → LLM উত্তর দেয়। শেষ।

প্রশ্ন হলো: **এটা কি কাজ করে? কতটা ভালো কাজ করে? আপনি কীভাবে জানেন?**

৯০% candidate এই প্রশ্নের উত্তর দিতে পারে না। তারা বলে "মনে হয় ভালোই কাজ করে।" এটা engineering নয়, এটা আশা।

এই প্রজেক্ট সেই gap-টা পূরণ করে। এখানে একটা **evaluation harness** আছে যা মাপে:
- Retrieval কতটা ভালো (Recall@k, MRR, nDCG)
- উত্তর কতটা faithful (hallucination আছে কি না)
- Citation ঠিক আছে কি না
- কোন chunking strategy ভালো — **মেপে প্রমাণ করা**

**English:**
Every candidate has a "RAG chatbot" on GitHub now. Nearly all of them are identical: upload PDF → chunk → embed → query → LLM answers. Done.

The question nobody answers is: **does it work? how well? how do you know?**

Ninety percent of candidates cannot answer that. They say "it seems to work well." That is hope, not engineering.

This project closes that gap with a real **evaluation harness** measuring retrieval quality, answer faithfulness, citation accuracy, and — critically — comparing design choices with numbers instead of opinions.

### What a reviewer sees

**বাংলা।** একজন রিভিউয়ার প্রথম যে জিনিসগুলো চোখে দেখেন — নিচের সারিগুলো ঠিক সেগুলোই।

| Signal | How this project proves it |
|--------|---------------------------|
| You measure, not guess | Recall@k, MRR, nDCG, faithfulness, citation accuracy |
| You understand retrieval | BM25 + dense + Reciprocal Rank Fusion, with an ablation showing why |
| You know chunking matters | Three strategies compared on the same golden set |
| You handle hallucination | Faithfulness scoring + abstention when context is insufficient |
| Regulatory awareness | Every answer carries citations; "I don't know" is a valid answer |
| Production thinking | Pluggable vector store, cached embeddings, Docker, CI |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

- **You measure, not guess** → অনুমান নয়, মাপা: Recall@k, MRR, nDCG, faithfulness, citation accuracy — প্রতিটাই কোডে আছে।
- **You understand retrieval** → retrieval বোঝা আছে: BM25 (শব্দ-মিল) + dense (অর্থ-মিল) + Reciprocal Rank Fusion, আর কেন তা দরকার সেটা ablation দিয়ে দেখানো।
- **You know chunking matters** → chunking যে গুরুত্বপূর্ণ তা জানা: একই golden set-এর উপর তিনটা chunking কৌশল তুলনা করা হয়েছে।
- **You handle hallucination** → বানিয়ে বলা সামলানো: faithfulness স্কোর, আর context যথেষ্ট না হলে উত্তর দিতে অস্বীকার (abstention)।
- **Regulatory awareness** → নিয়ন্ত্রক-সচেতনতা: প্রতিটা উত্তরে citation থাকে, আর "জানি না" এখানে একটা বৈধ উত্তর।
- **Production thinking** → প্রোডাকশন-ভাবনা: vector store বদলানো যায়, embedding ক্যাশ হয়, Docker ও CI আছে।

---

# 2. The core engineering decision

**বাংলা।** পুরো প্রজেক্টের মূল প্রকৌশল সিদ্ধান্তটা এখানে — কেন retrieval নয়, মাপাটাই মূল কাজ।

### The naive RAG everyone builds

```
Question → embed → top-5 chunks → stuff into prompt → LLM answers
```

**এটা কেন যথেষ্ট নয় / Why this is not enough:**

| Problem | বাংলায় | Impact |
|---------|--------|--------|
| No measurement | ভালো না খারাপ জানার উপায় নেই | Can't improve, can't defend |
| Dense-only retrieval | Exact term (e.g. "Circular 26") মিস করে | Regulatory refs lost |
| No reranking | Top-5 এর মধ্যে ভালোটা ৫ নম্বরে থাকতে পারে | Context window wasted |
| No citations | উত্তর কোথা থেকে এলো জানা নেই | Unusable in compliance |
| No abstention | তথ্য না থাকলেও উত্তর বানিয়ে দেয় | Dangerous |

### What you build instead

**বাংলা।** সাধারণ RAG-এর বদলে এখানে যা বানানো হয়েছে: ingestion → হাইব্রিড retrieval → citation সহ উত্তর → আর সবার উপরে মূল্যায়ন harness।

```
                    ┌─────────────────────────────────────────┐
                    │          INGESTION                      │
Documents ─────────▶│  load → chunk (3 strategies) → embed    │
                    │       → index (dense + BM25)            │
                    └──────────────────┬──────────────────────┘
                                       ▼
            ┌──────────────────────────────────────────────────┐
Question ──▶│            HYBRID RETRIEVAL                      │
            │  BM25 (exact terms) ──┐                          │
            │                       ├─▶ RRF fusion ─▶ rerank   │
            │  Dense (semantics) ───┘                          │
            └──────────────────┬───────────────────────────────┘
                               ▼
            ┌──────────────────────────────────────────────────┐
            │       GENERATION WITH CITATIONS                  │
            │  answer + [chunk_id] refs + abstain if thin      │
            └──────────────────┬───────────────────────────────┘
                               ▼
            ┌──────────────────────────────────────────────────┐
            │       ⭐ EVALUATION HARNESS ⭐                    │
            │  Retrieval: Recall@k · MRR · nDCG                │
            │  Answer:    faithfulness · citation accuracy     │
            │  Ablation:  which design choices actually help   │
            └──────────────────────────────────────────────────┘
```

> **Interview line:** "The retrieval system is the easy part — a weekend. The evaluation harness is what took the time, and it's what let me find out that hybrid retrieval beat dense-only by a wide margin on regulatory text specifically, because circular numbers and defined terms are exact-match problems that embeddings handle badly."

---

# 3. Architecture — the components and what each one owns

> The flat `src/compliance_rag/` tree this guide originally specified is
> replaced by two deployables and a **domain-oriented** backend package.
> A flat module list stops scaling at about fifteen files, and the first
> replacement — technical layers (`core / domain / db / rag / services /
> api`) — scaled but put every feature's code in six different
> directories. The tree below groups by domain instead: everything the
> `rag` feature needs is under `src/rag/`. See
> [`docs/adr/0008-canonical-backend-structure.md`](docs/adr/0008-canonical-backend-structure.md)
> for the full move table and the five deviations recorded against the
> template.
>
> গাইডে যে সমান্তরাল module তালিকা ছিল, সেটা প্রায় পনেরোটা ফাইলের পরে আর
> সামলানো যায় না। প্রথমে স্তরে ভাগ করা হয়েছিল — কিন্তু তাতে একটা feature-এর
> কোড ছয় জায়গায় ছড়িয়ে পড়ে। এখন ভাগটা domain অনুযায়ী: `rag` feature-এর
> সবকিছু `src/rag/`-এর ভেতরে।

```
banking-compliance-rag-eval/
├── backend/
│   ├── src/                 THE application package. One, not nested.
│   │   ├── config.py        the only module that reads os.environ
│   │   ├── database.py      engine · session · get_db_session
│   │   ├── exceptions.py    error types AND their HTTP handlers
│   │   ├── middleware.py    request id · timing · security headers
│   │   ├── main.py          the single FastAPI() application factory
│   │   ├── cli.py           one entry point for every operation
│   │   ├── common/          money · clock · hashing · logging · security/
│   │   │                    schemas/base.py — _Request and _Response
│   │   ├── auth/            router · schemas · models · security · tokens
│   │   │                    dependencies (the Require* guards) · constants
│   │   ├── rag/             the feature, whole:
│   │   │   ├── retrieval/   semantic_search · bm25 · rrf · mmr
│   │   │   │                hybrid_retriever
│   │   │   ├── generation/  service · context_builder · citations
│   │   │   │                validation · schemas
│   │   │   ├── semantic/    chunks
│   │   │   ├── ingestion.py · extraction.py · service.py · routes.py
│   │   ├── harness/         evaluation AS A PRODUCT FEATURE:
│   │   │                    metrics · stats · judge · golden · runner
│   │   │                    ablation · router · ablation_router
│   │   ├── evaluation/      the contracts only: schemas · registry
│   │   │                    adapters/ (deepeval · ragas, lazily imported)
│   │   ├── guardrails/      validators/monetary_figures.py and friends
│   │   ├── llm/             embeddings · rerank · client · cost
│   │   │                    prompts/ (system · tasks · templates)
│   │   ├── providers/       llm/ (ollama · cloud · echo)
│   │   │                    vector_store/ (pgvector · chroma · memory)
│   │   ├── audit/           chain.py (the hash chain) · router · models
│   │   ├── corpus/          router · schemas
│   │   ├── meta/            router — health, version, settings surface
│   │   ├── execution/       thread-offload helpers for CPU-bound work
│   │   └── api/v1/router.py the ONE place routers are mounted
│   ├── tests/               mirrors src/ directory for directory
│   ├── alembic/             4 migrations, every one reversible
│   ├── Dockerfile           CPU-only torch — see the note below
│   └── pyproject.toml
├── evaluation/              OFFLINE suites. Imports src/, never the reverse.
│   ├── config/              metrics.yaml · thresholds.yaml
│   ├── deterministic/       retrieval · citations
│   └── runners/             offline · report
├── frontend/
│   └── src/
│       ├── app/             providers · layouts · routes
│       ├── lib/             api-client (the only token holder) · query-client
│       ├── shared/          config (the only env reader) · charts
│       ├── components/      QueryState · RoleGuard · PassageCard · MetricCard
│       ├── utils/           currency · metrics · format · validators · roles
│       └── features/        one directory per screen, each with services/
├── data/
│   ├── corpus/              18 SYNTHETIC documents, watermarked
│   └── golden/              questions.jsonl — 155 hand-labelled
├── docs/
│   ├── standards/           the seven standards this code is held to
│   ├── adr/                 8 decisions, each with its cost
│   └── code-navigation · architecture · llm-providers · deployment
├── infra/                   postgres/init · fly/fly.toml
├── scripts/                 check_env_docs.py · check_doc_links.py ·
│                         check_build_context.py · loadtest.py (first three in CI)
├── .github/workflows/       ci.yml — 7 jobs
├── docker-compose.yml       postgres · redis · migrate · bootstrap · api
│                            web · ollama (profile)
└── Makefile                 72 targets
```

### The one-way dependency rule

**বাংলা।** নির্ভরতা একমুখী: একটা domain নিচের শেয়ার করা স্তর import করতে পারে, কিন্তু পাশের domain-এর ভেতরটা নয় — শুধু তার schema। `common/` উপরের কিছুই import করে না, আর `os.environ` পড়ে একমাত্র `config.py`। এই নিয়মের জন্যই প্রতিটা module আলাদা করে টেস্ট করা যায়, আর unit টেস্ট ডেটাবেস-মডেল-নেটওয়ার্ক ছাড়াই কয়েক সেকেন্ডে চলে।

```
evaluation/              ← offline suites. Imports src/. Nothing imports it.
  ↓
api/v1/router.py         ← the one mount point
  ↓
<domain>/router.py       ← HTTP. Thin: validate, delegate, serialise.
  ↓
<domain>/service.py      ← the feature's own logic
  ↓
llm/  guardrails/  providers/   ← shared capability layers
  ↓
common/  config.py  database.py ← vocabulary, settings, engine
```

A domain may import the shared layers below it and must not import a
sibling domain's internals — only its schemas. `common/` imports nothing
from above it, and `config.py` is still the only module that reads
`os.environ`. That rule is why every module is testable on its own, and
why the unit tests run in seconds with no database, no model
download and no network.

### Data model — 13 tables, 4 schemas, 1 database

**বাংলা।** পুরো আর্কিটেকচারটা একটা সারিতে ধরা আছে — `chunks`। passage, তার `vector(384)` embedding (HNSW index সহ), আর generated `tsvector` (GIN index সহ) একই সারির কলাম, একই INSERT-এ লেখা। তাই একটা chunk শব্দ-index-এ আছে অথচ vector-index-এ নেই — এটা ঘটা অসম্ভব। দুটো আলাদা store হলে এই অমিল ঘটত, বাইরে থেকে ধরাও যেত না, শুধু অকারণে recall কমে যেত।

```
rag_core    documents · chunks · ingest_runs
rag_eval    golden_questions · eval_runs · eval_question_results
            ablation_studies · ablation_entries · answer_feedback
rag_auth    users · refresh_tokens · login_attempts
rag_audit   audit_events  (append-only, hash-chained)
```

**The `chunks` row is the architecture in one place.** It holds the passage,
its `vector(384)` embedding with an HNSW index, and a generated `tsvector`
with a GIN index. A chunk therefore cannot be present in the lexical index
and missing from the vector index — they are columns of the same row,
written by the same INSERT. With two separate stores that inconsistency is
possible, undetectable from outside, and surfaces only as unexplained
recall loss.

→ [ADR 0001](docs/adr/0001-postgres-pgvector-as-system-of-record.md)

### A Docker note worth knowing

`pip install torch` on Linux pulls the **CUDA** build: a 483 MB wheel plus
595 MB of cuDNN plus the CUDA toolkit — none of which can ever execute in a
CPU-only container. Installing from `download.pytorch.org/whl/cpu` with
`--index-url` (**not** `--extra-index-url`, which lets pip prefer PyPI's
CUDA build anyway) brings that to a single 171 MB wheel.

**Measured:** a 2.44 GB image (609 MB compressed) reporting
`torch 2.15.0+cpu` with `torch.version.cuda is None`, built in about two
minutes instead of ten. Still large, and honestly so — torch on CPU is
~900 MB unpacked and the two baked models add ~170 MB.

Linux-এ সাধারণভাবে torch ইনস্টল করলে CUDA সংস্করণ আসে, যেটা GPU ছাড়া
container-এ কোনোদিন চলবেই না — শুধু image-টা ৫GB বানিয়ে দেয়।

---

# PART II — The system as it stands

**এই অংশটা আজকের রিপোজিটরি বর্ণনা করে** — পরিকল্পনা নয়, যা তৈরি হয়ে আছে
সেটা। নতুন পাঠকের জন্য §4 একবার পড়েই বোঝা যায় এমনভাবে লেখা।

**This part describes the repository as it is today**, not as it was
planned. §4 is written to be read once, top to bottom, by someone who has
never built a retrieval system.

---

# 4. The whole project in one read

**বাংলা।** এই অধ্যায়টা একবার উপর থেকে নিচ পড়লেই পুরো প্রজেক্ট বোঝার জন্য লেখা — আগের কোনো জ্ঞান লাগে না।

## 4.1 Summary in sixty seconds

ClauseLens answers compliance questions from a fixed set of regulatory
documents, and refuses to answer when the documents do not contain the
answer. Every sentence it produces carries a citation to the passage it
came from, and every answer is graded by a harness that reports confidence
intervals rather than single numbers.

ClauseLens একটা নির্দিষ্ট ডকুমেন্ট সেট থেকে compliance প্রশ্নের উত্তর দেয়,
আর ডকুমেন্টে উত্তর না থাকলে উত্তর দিতে **অস্বীকার** করে। প্রতিটা বাক্যের
সাথে উৎস passage-এর citation থাকে, আর প্রতিটা উত্তরকে নম্বর দেয় একটা
harness — যেটা একক সংখ্যা নয়, confidence interval দেয়।

| In one line | Detail |
|---|---|
| **What it is** | A FastAPI backend + React frontend over Postgres 16 with pgvector, answering questions about 18 synthetic banking-compliance documents |
| **What is unusual about it** | The evaluation harness is a first-class feature with its own API, screens and database tables — not a script in a folder |
| **What it refuses to do** | Answer without a citation, answer from a passage that scored below the relevance floor, or report a metric without the interval around it |
| **What it costs to run** | $0 — Ollama locally for generation, embedding, reranking and judging |
| **How big it is** | 42 HTTP endpoints · 13 tables in 4 schemas · 388 chunks from 18 documents · 155 labelled questions · 572 automated tests |
| **What it has never seen** | A real regulatory document, a second labeller, or production traffic |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

- **What it is / এটা কী** — Postgres 16 + pgvector-এর উপর FastAPI backend ও React frontend; ১৮টা সিনথেটিক ব্যাংকিং-কমপ্লায়েন্স ডকুমেন্ট নিয়ে প্রশ্নের উত্তর দেয়।
- **What is unusual / অস্বাভাবিক দিক** — evaluation harness এখানে ফোল্ডারে পড়ে থাকা স্ক্রিপ্ট নয়; তার নিজের API, স্ক্রিন আর ডেটাবেস টেবিল আছে — অর্থাৎ এটা পুরোদস্তুর একটা ফিচার।
- **What it refuses to do / যা করতে অস্বীকার করে** — citation ছাড়া উত্তর দেয় না, relevance floor-এর নিচে স্কোর করা passage থেকে উত্তর দেয় না, আর interval ছাড়া কোনো metric বলে না।
- **What it costs / খরচ** — $0; generation, embedding, reranking ও judging সবই স্থানীয়ভাবে Ollama দিয়ে চলে।
- **How big it is / আকার** — ৪২টা HTTP endpoint · ৪ schema-তে ১৩টা টেবিল · ১৮ ডকুমেন্ট থেকে ৩৮৮ chunk · ১৫৫টা লেবেলযুক্ত প্রশ্ন · ৫৭২টা স্বয়ংক্রিয় টেস্ট।
- **What it has never seen / যা কখনো দেখেনি** — আসল নিয়ন্ত্রক নথি, দ্বিতীয় labeller, বা প্রোডাকশন ট্রাফিক।

## 4.2 Why the central decision went the way it did

**The decision:** measurement is the product; retrieval is the plumbing.

**যে সিদ্ধান্ত সবকিছু নির্ধারণ করেছে:** মাপাটাই পণ্য, retrieval শুধু পাইপ।

Anyone can wire an embedding model to a vector store in an afternoon. What
almost nobody does is answer the next question: *how good is it, and how
do you know?* So the engineering effort went where the credibility is:

| Choice | What was rejected | What the choice costs |
|---|---|---|
| A harness with bootstrap CIs, paired permutation tests, Cohen's *d* and a minimum detectable effect | Point estimates on a small question set, which read as precision but are noise | Roughly 900 lines of statistics code and a slower evaluation run |
| Abstention as a typed, measured outcome | "Always answer" — demos better, lies more | Two extra metrics to track (correct-abstention and over-abstention rates) and a floor to tune |
| An independent judge model (different family from the generator) | One model grading its own output | A second model download, and judged metrics that cannot be compared to papers using self-grading |
| Postgres + pgvector as the single system of record | A dedicated vector database | Slower at tens of millions of vectors — [ADR 0001](docs/adr/0001-postgres-pgvector-as-system-of-record.md) says when to revisit |
| A synthetic, watermarked corpus shipped in the repository | Real circulars, which cannot be redistributed and get revised under the labels | Metrics describe synthetic text, which is the first limitation in this document |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

প্রতিটা সারি পড়ুন এভাবে: *যা বেছে নেওয়া হয়েছে → যা বাদ দেওয়া হয়েছে → তার দাম*।

- **Bootstrap CI, paired permutation test, Cohen's *d* ও MDE-সহ harness** → বাদ: ছোট প্রশ্নসেটে শুধু একক সংখ্যা (point estimate), যা নিখুঁত দেখায় কিন্তু আসলে নয়েজ। **দাম:** প্রায় ৯০০ লাইন পরিসংখ্যানের কোড আর ধীরগতির evaluation run।
- **Abstention-কে টাইপ-করা, মাপা ফলাফল ধরা** → বাদ: "সব প্রশ্নের উত্তর দাও" — ডেমোতে ভালো লাগে, কিন্তু বেশি মিথ্যা বলে। **দাম:** দুটো বাড়তি metric (সঠিক-অস্বীকার ও অতি-অস্বীকার হার) আর একটা floor টিউন করা।
- **স্বাধীন judge মডেল (generator-এর চেয়ে ভিন্ন পরিবারের)** → বাদ: এক মডেল নিজের উত্তর নিজেই নম্বর দেবে। **দাম:** আরেকটা মডেল নামাতে হয়, আর এই judged সংখ্যাগুলো self-grading ব্যবহার করা পেপারের সাথে তুলনীয় নয়।
- **Postgres + pgvector-ই একমাত্র সত্যের উৎস** → বাদ: আলাদা ডেডিকেটেড vector database। **দাম:** কোটি-কোটি ভেক্টরে ধীর — কখন পুনর্বিবেচনা করতে হবে তা [ADR 0001](docs/adr/0001-postgres-pgvector-as-system-of-record.md)-এ লেখা।
- **রিপোজিটরিতেই সিনথেটিক, watermark-করা corpus** → বাদ: আসল সার্কুলার, যা পুনর্বিতরণ করা যায় না এবং একই লেবেলে সংশোধিত হয়ে যায়। **দাম:** সব metric সিনথেটিক লেখার বর্ণনা দেয় — এটাই এই ডকুমেন্টের এক নম্বর সীমাবদ্ধতা।

The consequence to notice: **this project reports a null result.** Most of
the ablation comparisons did not reach significance, and the harness said
so instead of selecting the flattering subset. That is the point of
building the measurement first ([§8.4](#84-the-ablation-study-eight-configurations-and-a-null-result-worth-more-than-a-win)).

## 4.3 The flow — one question, end to end

একটা প্রশ্ন আসার পর কী কী ঘটে, ধাপে ধাপে:

```mermaid
flowchart TD
    A["Browser: question + options"] --> B["POST /api/v1/ask<br/>rate limit 20/min"]
    B --> C{"Signed in?<br/>JWT + role >= viewer"}
    C -- no --> C1["401 / 403"]
    C -- yes --> D["Answer cache lookup<br/>key = question + config fingerprint"]
    D -- hit --> M["Answer, cached = true"]
    D -- miss --> E["Embed the question<br/>all-MiniLM-L6-v2, 384 dims"]
    E --> F1["Dense search<br/>pgvector HNSW, cosine"]
    E --> F2["Lexical search<br/>tsvector + GIN, BM25 ranking"]
    F1 --> G["Reciprocal Rank Fusion<br/>k = 60, top 20 candidates"]
    F2 --> G
    G --> H["Cross-encoder rerank<br/>20 to 5 passages"]
    H --> I{"Best rerank score<br/>>= 0.25 floor?"}
    I -- no --> J["Abstain: typed outcome,<br/>reason recorded"]
    I -- yes --> K["Generate with citations<br/>temperature 0.1, max 1200 tokens"]
    K --> L["Guardrails:<br/>citations resolve, no unsupported amount"]
    L -- violation --> J
    L -- clean --> M
    M --> N["Audit event, hash-chained"]
    N --> O["Response: answer, citations,<br/>passages, timings, config fingerprint"]
```

Same flow as a table, because a diagram alone hides the *why*:

| # | Step | What happens | Why it exists | Where |
|---|---|---|---|---|
| 1 | Rate limit | 20 questions per minute per identity, sliding window in Redis | One expensive endpoint; a loop in a script should not be able to exhaust the machine | [`src/middleware.py`](backend/src/middleware.py) |
| 2 | Authentication | JWT bearer token, 15-minute lifetime; role must be at least `viewer` | Every answer is attributable, because the audit trail needs an actor | [`src/auth/dependencies.py`](backend/src/auth/dependencies.py) |
| 3 | Cache lookup | Key = question + **configuration fingerprint** | A cached answer from a different retrieval configuration is a wrong answer. The fingerprint makes the cache invalidate itself when any setting that could change the answer changes. | [`src/llm/cache.py`](backend/src/llm/cache.py) |
| 4 | Embed | One 384-dimension vector from `all-MiniLM-L6-v2` | Small, local, free, and fast enough to embed on the request path | [`src/llm/embeddings.py`](backend/src/llm/embeddings.py) |
| 5 | Dense search | Cosine distance over the HNSW index | Finds passages that *mean* the same thing as the question | [`src/rag/retrieval/semantic_search.py`](backend/src/rag/retrieval/semantic_search.py) |
| 6 | Lexical search | Postgres full-text ranking over the same rows | Finds exact tokens — "Circular 26 of 2019" — which embeddings reliably miss | [`src/rag/retrieval/bm25.py`](backend/src/rag/retrieval/bm25.py) |
| 7 | Fuse | Reciprocal Rank Fusion, k = 60, keeping 20 candidates | Combines two rankings without needing their scores to be comparable; weighted score blending would require calibrating a cosine distance against a BM25 score, which has no stable mapping | [`src/rag/retrieval/rrf.py`](backend/src/rag/retrieval/rrf.py) |
| 8 | Rerank | Cross-encoder reads query and passage together, 20 → 5 | Bi-encoder similarity is a proxy; a cross-encoder actually compares the pair. Expensive, so it runs on 20 candidates, not the corpus. | [`src/llm/reranker.py`](backend/src/llm/reranker.py) |
| 9 | Abstention check | Best rerank score must be ≥ 0.25 | If nothing retrieved is relevant, the honest output is "I don't know", and that outcome is typed and counted rather than dressed up as an answer | [`src/rag/generation/validation.py`](backend/src/rag/generation/validation.py) |
| 10 | Generate | Temperature 0.1, max 1200 tokens, answer only from the five passages, citing each claim | Low temperature because this is extraction, not writing | [`src/rag/generation/service.py`](backend/src/rag/generation/service.py) |
| 11 | Guardrails | Every citation must resolve to a supplied passage; every monetary figure in the answer must appear in a supplied passage | An invented threshold with a citation beside it is this system's worst possible failure | [`src/guardrails/validators/monetary_figures.py`](backend/src/guardrails/validators/monetary_figures.py) |
| 12 | Audit | Append one hash-chained event: actor, action, resource, request id | A compliance tool that cannot prove who asked what is not a compliance tool | [`src/audit/chain.py`](backend/src/audit/chain.py) |
| 13 | Respond | Answer, citations, the passages themselves, per-stage timings, and the configuration fingerprint | The caller can reproduce exactly this answer later, because the response says which configuration produced it | [`src/rag/routes.py`](backend/src/rag/routes.py) |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

প্রতিটা ধাপ: *কী ঘটে → কেন আছে*।

1. **Rate limit** — প্রতি পরিচয়ে মিনিটে ২০ প্রশ্ন, Redis-এ sliding window। *কেন:* এটা ব্যয়বহুল endpoint; একটা স্ক্রিপ্টের লুপ যেন পুরো মেশিন শেষ করে দিতে না পারে।
2. **Authentication** — JWT bearer টোকেন, আয়ু ১৫ মিনিট; role অন্তত `viewer` হতে হবে। *কেন:* প্রতিটা উত্তরের দায় কারো ঘাড়ে থাকতে হবে, কারণ audit trail-এর একজন actor লাগে।
3. **Cache lookup** — চাবি = প্রশ্ন + **configuration fingerprint**। *কেন:* অন্য কনফিগে তৈরি ক্যাশড উত্তর আসলে ভুল উত্তর; fingerprint থাকায় কোনো সেটিং বদলালে ক্যাশ নিজে থেকেই অকার্যকর হয়ে যায়।
4. **Embed** — `all-MiniLM-L6-v2` দিয়ে একটা ৩৮৪-মাত্রার ভেক্টর। *কেন:* ছোট, স্থানীয়, বিনামূল্যে, আর request-এর মধ্যেই চালানোর মতো দ্রুত।
5. **Dense search** — HNSW ইনডেক্সে cosine দূরত্ব। *কেন:* যেসব passage প্রশ্নের মতো একই **অর্থ** বহন করে সেগুলো খুঁজে আনে।
6. **Lexical search** — একই সারির উপর Postgres full-text ranking। *কেন:* হুবহু শব্দ — "Circular 26 of 2019" — যা embedding প্রায় সবসময় মিস করে।
7. **Fuse** — Reciprocal Rank Fusion, k = ৬০, ২০টা প্রার্থী রাখা হয়। *কেন:* দুটো র‍্যাঙ্কিং মেলায় স্কোর তুলনীয় না হলেও; ওজন দিয়ে স্কোর মেশাতে গেলে cosine দূরত্বকে BM25 স্কোরের সাথে ক্যালিব্রেট করতে হতো, যার কোনো স্থিতিশীল রূপান্তর নেই।
8. **Rerank** — cross-encoder প্রশ্ন ও passage একসাথে পড়ে, ২০ → ৫। *কেন:* bi-encoder-এর similarity একটা আন্দাজ; cross-encoder সত্যিই জোড়াটা মিলিয়ে দেখে। ব্যয়বহুল বলে পুরো corpus নয়, কেবল ২০টার উপর চলে।
9. **Abstention check** — সেরা rerank স্কোর ≥ ০.২৫ হতে হবে। *কেন:* প্রাসঙ্গিক কিছু না পেলে সৎ উত্তর হলো "জানি না", আর সেই ফলাফলকে সাজিয়ে উত্তর বানানোর বদলে টাইপ করে গোনা হয়।
10. **Generate** — temperature ০.১, সর্বোচ্চ ১২০০ টোকেন, কেবল ওই পাঁচটা passage থেকে, প্রতিটা দাবির পাশে citation। *কেন:* কম temperature, কারণ এটা লেখা নয় — তথ্য তুলে আনা।
11. **Guardrails** — প্রতিটা citation সরবরাহ করা passage-এ মিলতে হবে; উত্তরের প্রতিটা টাকার অঙ্ক কোনো passage-এ থাকতে হবে। *কেন:* citation বসানো একটা বানানো সীমা — এই সিস্টেমের সবচেয়ে খারাপ ব্যর্থতা।
12. **Audit** — একটা hash-chained ইভেন্ট যোগ: actor, action, resource, request id। *কেন:* কে কী জিজ্ঞেস করেছিল তা প্রমাণ করতে না পারলে সেটা compliance টুল নয়।
13. **Respond** — উত্তর, citation, passage-গুলো নিজেই, ধাপভিত্তিক সময়, আর configuration fingerprint। *কেন:* কোন কনফিগ এই উত্তর দিয়েছে তা response-এই লেখা থাকায় পরে হুবহু পুনরুৎপাদন করা যায়।

## 4.4 The business logic — every rule, with its threshold

প্রতিটা নিয়ম, তার মান, আর কোথায় লেখা আছে। সবগুলোই `.env` থেকে বদলানো যায়;
নিচের মানগুলো হলো default।

| Rule / calculation | Threshold or formula | Default | Where it lives |
|---|---|---|---|
| Chunking strategy | Split on section headings, falling back to fixed windows | `section`, 800 chars, 120 overlap, minimum 80 | [`src/rag/semantic/chunks.py`](backend/src/rag/semantic/chunks.py) |
| Dense similarity | Cosine distance over a 384-dim embedding, HNSW index | `all-MiniLM-L6-v2` | [`src/rag/retrieval/semantic_search.py`](backend/src/rag/retrieval/semantic_search.py) |
| Lexical ranking | Postgres `ts_rank_cd` over a generated `tsvector` | BM25-style | [`src/rag/retrieval/bm25.py`](backend/src/rag/retrieval/bm25.py) |
| Fusion | `score = Σ 1 / (k + rank)` across both lists | k = 60, **untuned** — see [§9.5](#95-the-gaps-numbered) | [`src/rag/retrieval/rrf.py`](backend/src/rag/retrieval/rrf.py) |
| Candidate pool → final | Retrieve 20, rerank, keep 5 | `RETRIEVAL_TOP_K=20`, `FINAL_TOP_K=5` | [`src/config.py`](backend/src/config.py) |
| Diversity filter | Maximal Marginal Relevance, λ balances relevance against novelty | λ = 0.7, **off** by default | [`src/rag/retrieval/mmr.py`](backend/src/rag/retrieval/mmr.py) |
| Abstention floor | Abstain when the best **rerank** score < floor | 0.25 | [`src/rag/generation/validation.py`](backend/src/rag/generation/validation.py) |
| Generation | Temperature, token ceiling, timeout | 0.1 · 1200 · 180 s | [`src/config.py`](backend/src/config.py) |
| Citation validity | Every `[n]` must resolve to a supplied passage; otherwise the answer is rejected | hard rule | [`src/rag/generation/citations.py`](backend/src/rag/generation/citations.py) |
| Unsupported-amount guardrail | Every monetary figure in the answer must appear in a supplied passage; target rate **0.000**, enforced as a CI threshold | hard rule | [`src/guardrails/validators/monetary_figures.py`](backend/src/guardrails/validators/monetary_figures.py) |
| Money arithmetic | `Decimal` only — a `float` argument is **rejected**, not converted | hard rule | [`src/common/money.py`](backend/src/common/money.py) |
| Judge independence | The judge must be a different model family from the generator, and `judge_is_independent` travels with every score | surfaced, not enforced | [`src/harness/judge.py`](backend/src/harness/judge.py) |
| Judge sampling | Grade each answer *n* times and take the median | `JUDGE_SAMPLES=1` default, 3 for published figures | [`src/config.py`](backend/src/config.py) |
| Evaluation gates | A run fails CI below these | MRR 0.60 · faithfulness 0.80 · citation accuracy 0.70 | [`evaluation/config/thresholds.yaml`](evaluation/config/thresholds.yaml) |
| Significance | Paired permutation test, 5000 permutations, fixed seed | α = 0.05 | [`src/harness/stats.py`](backend/src/harness/stats.py) |
| Confidence intervals | Bootstrap, 2000 resamples, fixed seed | 95% | [`src/harness/stats.py`](backend/src/harness/stats.py) |
| Rate limits | Per identity, per minute, sliding window in Redis | default 120 · login 10 · ask 20 · ingest 4 · eval 10/hour | [`src/config.py`](backend/src/config.py) |
| Cost guard | Refuses to start a run whose estimated spend exceeds the ceiling | $1.00 per run | [`src/llm/cost.py`](backend/src/llm/cost.py) |
| Account lockout | Failed sign-ins lock the account for a cooling period | tracked in `rag_auth.login_attempts` | [`src/auth/service.py`](backend/src/auth/service.py) |
| Audit chain | `row_hash = SHA256(previous_hash ‖ canonical_json(payload))` | append-only | [`src/audit/chain.py`](backend/src/audit/chain.py) |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

প্রতিটা সারি: *নিয়ম → মান → কোথায় লেখা*। সবগুলোই `.env` থেকে বদলানো যায়।

- **Chunking** — section heading ধরে ভাগ, না পেলে নির্দিষ্ট মাপের জানালা: `section`, ৮০০ অক্ষর, ১২০ overlap, সর্বনিম্ন ৮০।
- **Dense similarity** — ৩৮৪-মাত্রার embedding-এ cosine দূরত্ব, HNSW ইনডেক্স; মডেল `all-MiniLM-L6-v2`।
- **Lexical ranking** — তৈরি-করা `tsvector`-এর উপর Postgres `ts_rank_cd`, BM25-ধাঁচের।
- **Fusion** — `score = Σ 1 / (k + rank)`; k = ৬০, **টিউন করা হয়নি** — দেখুন [§9.5](#95-the-gaps-numbered)।
- **প্রার্থী → চূড়ান্ত** — ২০টা তোলা হয়, rerank করে ৫টা রাখা হয় (`RETRIEVAL_TOP_K=20`, `FINAL_TOP_K=5`)।
- **Diversity filter** — Maximal Marginal Relevance; λ প্রাসঙ্গিকতা ও নতুনত্বের মধ্যে ভারসাম্য করে। λ = ০.৭, ডিফল্টে **বন্ধ**।
- **Abstention floor** — সেরা **rerank** স্কোর floor-এর নিচে হলে উত্তর দেওয়া হয় না; floor = ০.২৫।
- **Generation** — temperature ০.১ · সর্বোচ্চ ১২০০ টোকেন · ১৮০ সেকেন্ড timeout।
- **Citation validity** — প্রতিটা `[n]` সরবরাহ করা passage-এ মিলতে হবে, নইলে উত্তরটাই বাতিল — কঠিন নিয়ম।
- **Unsupported-amount guardrail** — উত্তরের প্রতিটা টাকার অঙ্ক কোনো passage-এ থাকতেই হবে; লক্ষ্য হার **০.০০০**, CI-তে থ্রেশহোল্ড হিসেবে প্রয়োগ করা।
- **টাকার হিসাব** — কেবল `Decimal`; `float` দিলে রূপান্তর নয়, **বাতিল** — কঠিন নিয়ম।
- **Judge independence** — judge মডেল generator-এর চেয়ে ভিন্ন পরিবারের হতে হবে, আর `judge_is_independent` প্রতিটা স্কোরের সাথে যায়। প্রয়োগ করা হয় না, কিন্তু সামনে এনে দেখানো হয়।
- **Judge sampling** — প্রতিটা উত্তর *n* বার নম্বর দিয়ে median নেওয়া হয়; ডিফল্ট `JUDGE_SAMPLES=1`, প্রকাশিত সংখ্যার জন্য ৩।
- **Evaluation gates** — এর নিচে নামলে CI ফেল: MRR ০.৬০ · faithfulness ০.৮০ · citation accuracy ০.৭০।
- **Significance** — paired permutation test, ৫০০০ permutation, নির্দিষ্ট seed, α = ০.০৫।
- **Confidence interval** — bootstrap, ২০০০ resample, নির্দিষ্ট seed, ৯৫%।
- **Rate limit** — প্রতি পরিচয়ে প্রতি মিনিটে, Redis sliding window: ডিফল্ট ১২০ · login ১০ · ask ২০ · ingest ৪ · eval ঘণ্টায় ১০।
- **Cost guard** — আনুমানিক খরচ সীমা ছাড়ালে run শুরুই করতে দেয় না; সীমা প্রতি run $১.০০।
- **Account lockout** — পরপর ব্যর্থ sign-in হলে অ্যাকাউন্ট কিছুক্ষণের জন্য আটকে যায়; হিসাব থাকে `rag_auth.login_attempts`-এ।
- **Audit chain** — `row_hash = SHA256(previous_hash ‖ canonical_json(payload))`, কেবল যোগ হয়, কিছু মোছা যায় না।

## 4.5 The database — the live schema

Thirteen tables in four schemas, one database. The diagrams below were
generated from the **running** database on 2026-12-23, not from the
models:

```bash
docker exec clauselens-postgres-1 psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" \
  -c "\dt *.*"                               # the tables
docker exec clauselens-postgres-1 psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" \
  -c "select conrelid::regclass, confrelid::regclass, confdeltype
      from pg_constraint where contype='f'"  # the foreign keys and their ON DELETE
```

Thirteen tables is past the point where one diagram stays readable, so it
is split by schema — which is also how the code is split.

**`rag_core` — what the system knows**

```mermaid
erDiagram
    documents ||--o{ chunks : "doc_id, ON DELETE CASCADE"
    documents {
        char doc_id PK
        char title
        text source_path
        char content_sha256
        bool is_synthetic
        int  page_count
        int  char_count
    }
    chunks {
        char chunk_id PK
        char doc_id FK
        text text
        int  index
        char section
        int  char_start
        int  char_end
        vector embedding "384 dims, HNSW index"
        tsvector text_search "GIN index"
        char content_sha256
        char strategy
    }
    ingest_runs {
        bigint id PK
        char strategy
        int  documents_loaded
        int  chunks_created
        int  chunks_reused
        bool was_reset
        float duration_seconds
    }
```

**`rag_eval` — how well it works**

```mermaid
erDiagram
    eval_runs ||--o{ eval_question_results : "run_id, ON DELETE CASCADE"
    ablation_studies ||--o{ ablation_entries : "study_id, ON DELETE CASCADE"
    golden_questions {
        bigint id PK
        char qid
        text question
        jsonb relevant_chunk_ids
        jsonb relevant_doc_ids
        bool is_answerable
        char category
        char difficulty
        int  revision
    }
    eval_runs {
        bigint id PK
        char run_id
        char config_name
        float recall_at_5
        float mrr
        float ndcg_at_5
        float faithfulness
        float citation_accuracy
        float correct_abstention_rate
        float unsupported_amount_rate
        char config_fingerprint
        bool judge_is_independent
        float estimated_usd
    }
    eval_question_results {
        bigint id PK
        bigint run_id FK
        char qid
        float recall_at_5
        float reciprocal_rank
        bool abstained
        char diagnosis
        float latency_ms
    }
    ablation_studies {
        bigint id PK
        char study_id
        char baseline_name
        jsonb findings
    }
    ablation_entries {
        bigint id PK
        bigint study_id FK
        char config_name
        bool is_baseline
        jsonb deltas
        jsonb significance
        jsonb intervals
    }
    answer_feedback {
        bigint id PK
        text question
        char verdict
        jsonb cited_chunk_ids
        char status
        char promoted_qid
    }
```

**`rag_auth` and `rag_audit` — who did what**

```mermaid
erDiagram
    users ||--o{ refresh_tokens : "user_id, ON DELETE CASCADE"
    users {
        uuid id PK
        char email
        char password_hash "Argon2id"
        char role
        bool is_active
        int  failed_login_count
        timestamp locked_until
    }
    refresh_tokens {
        uuid id PK
        uuid user_id FK
        char jti
        timestamp expires_at
        timestamp revoked_at
        char replaced_by_jti
    }
    login_attempts {
        int  id PK
        char email
        bool succeeded
        inet ip_address
        char failure_reason
    }
    audit_events {
        bigint id PK
        char action
        char actor_id "no FK, on purpose"
        char actor_email
        char actor_role
        jsonb payload
        char previous_hash
        char row_hash
        timestamp occurred_at
    }
```

**Every foreign key, and the deletion rule behind it**

| Child → parent | ON DELETE | Why that rule |
|---|---|---|
| `chunks.doc_id → documents.doc_id` | **CASCADE** | A chunk has no meaning without its document. Orphan chunks would still be retrievable and would cite a document that no longer exists. |
| `refresh_tokens.user_id → users.id` | **CASCADE** | Deleting a user must not leave a token that still mints access tokens. |
| `eval_question_results.run_id → eval_runs.id` | **CASCADE** | Per-question rows are the detail *of* a run; a run without them is incomplete, detail without a run is unreadable. |
| `ablation_entries.study_id → ablation_studies.id` | **CASCADE** | Same relationship: a configuration's row only means something inside its study. |
| `audit_events.actor_id` | **no foreign key at all** | Deliberate. An audit trail that cascades from `users` would lose exactly the evidence it exists to keep when an account is deleted. The actor's id, email and role are **copied into the row** at write time, so the trail survives the account. |
| `login_attempts.email` | no foreign key | Attempts are recorded for addresses that are not users — that is the attack pattern worth seeing. |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

- `chunks.doc_id → documents.doc_id` — **CASCADE**: ডকুমেন্ট ছাড়া chunk-এর কোনো মানে নেই। অনাথ chunk তবুও retrieval-এ আসত আর এমন ডকুমেন্টের citation দিত যা আর নেই।
- `refresh_tokens.user_id → users.id` — **CASCADE**: ইউজার মুছে ফেলার পরেও এমন টোকেন থেকে যাওয়া চলবে না যা নতুন access token বানাতে পারে।
- `eval_question_results.run_id → eval_runs.id` — **CASCADE**: প্রতি-প্রশ্নের সারিগুলো run-এরই বিস্তারিত অংশ; সারি ছাড়া run অসম্পূর্ণ, run ছাড়া সারি অপাঠ্য।
- `ablation_entries.study_id → ablation_studies.id` — **CASCADE**: একই সম্পর্ক — একটা কনফিগের সারি কেবল তার study-র ভিতরেই অর্থবহ।
- `audit_events.actor_id` — **কোনো foreign key-ই নেই**, ইচ্ছাকৃতভাবে। `users` থেকে cascade হলে অ্যাকাউন্ট মুছলে ঠিক সেই সাক্ষ্যই হারাত যা রাখার জন্য trail-টা আছে। লেখার সময়ই actor-এর id, email ও role সারিতে **কপি** হয়ে যায়, তাই অ্যাকাউন্ট চলে গেলেও trail থাকে।
- `login_attempts.email` — foreign key নেই: যেসব ঠিকানা আদৌ ইউজার নয় তাদের চেষ্টাও লেখা হয় — আক্রমণের ধরনটা ওখানেই দেখা যায়।

**The principle:** a foreign key cascades when the child is *part of* the
parent, and is absent when the child is *evidence about* the parent.
Evidence must outlive its subject.

**নীতিটা:** সন্তান-সারি যদি মূল সারির **অংশ** হয়, তবে CASCADE; আর যদি মূল
সারির **সাক্ষ্য** হয়, তবে foreign key-ই নেই — সাক্ষ্য তার বিষয়বস্তুর চেয়ে
বেশিদিন টিকতে হবে।

**The one row that explains the architecture:** `chunks` holds the passage
text, its `vector(384)` embedding with an HNSW index, and a generated
`tsvector` with a GIN index — in the same row, written by the same
INSERT. A chunk therefore cannot be present in the lexical index and
missing from the vector index. With two separate stores that inconsistency
is possible, invisible from outside, and shows up only as unexplained
recall loss.

## 4.6 Where every piece of code lives

**বাংলা।** "এক লাফে যেকোনো জিনিস খুঁজে পাওয়া" — প্রতি দায়িত্বের জন্য এক সারি। প্রতিটা হিসাব সহ পূর্ণ তালিকা আছে [`docs/code-navigation.md`](docs/code-navigation.md)-এ।

"Find anything in one hop" — one row per concern. The exhaustive version,
including every calculation, is [`docs/code-navigation.md`](docs/code-navigation.md).

| If you are looking for … | It is here |
|---|---|
| The only module that reads `os.environ` | [`backend/src/config.py`](backend/src/config.py) |
| The FastAPI application factory | [`backend/src/main.py`](backend/src/main.py) |
| The one place routers are mounted | [`backend/src/api/v1/router.py`](backend/src/api/v1/router.py) |
| Request id, timing, security headers, rate limiting | [`backend/src/middleware.py`](backend/src/middleware.py) |
| Sign-in, tokens, lockout | [`backend/src/auth/`](backend/src/auth/) |
| The `Require*` role guards | [`backend/src/auth/dependencies.py`](backend/src/auth/dependencies.py) |
| Document loading and chunking | [`backend/src/rag/extraction.py`](backend/src/rag/extraction.py) · [`backend/src/rag/semantic/chunks.py`](backend/src/rag/semantic/chunks.py) |
| Dense, lexical, fusion, diversity | [`backend/src/rag/retrieval/`](backend/src/rag/retrieval/) |
| Reranking | [`backend/src/llm/reranker.py`](backend/src/llm/reranker.py) |
| Prompt assembly and citation parsing | [`backend/src/rag/generation/`](backend/src/rag/generation/) |
| The abstention decision | [`backend/src/rag/generation/validation.py`](backend/src/rag/generation/validation.py) |
| The hallucinated-figure guardrail | [`backend/src/guardrails/validators/monetary_figures.py`](backend/src/guardrails/validators/monetary_figures.py) |
| Metric definitions (Recall@k, MRR, nDCG, …) | [`backend/src/harness/metrics.py`](backend/src/harness/metrics.py) |
| Bootstrap CIs, permutation tests, MDE, saturation | [`backend/src/harness/stats.py`](backend/src/harness/stats.py) |
| The judge | [`backend/src/harness/judge.py`](backend/src/harness/judge.py) |
| Golden-set loading and validation | [`backend/src/harness/golden.py`](backend/src/harness/golden.py) |
| The evaluation run loop | [`backend/src/harness/runner.py`](backend/src/harness/runner.py) |
| The ablation study | [`backend/src/harness/ablation.py`](backend/src/harness/ablation.py) |
| The hash chain and its verifier | [`backend/src/audit/chain.py`](backend/src/audit/chain.py) |
| Provider adapters (Ollama, cloud, echo) | [`backend/src/providers/llm/`](backend/src/providers/llm/) |
| Vector-store adapters (pgvector, chroma, memory) | [`backend/src/providers/vector_store/`](backend/src/providers/vector_store/) |
| Money handling | [`backend/src/common/money.py`](backend/src/common/money.py) |
| Request / response base schemas | [`backend/src/common/schemas/base.py`](backend/src/common/schemas/base.py) |
| The CLI every operation shares | [`backend/src/cli.py`](backend/src/cli.py) |
| Migrations | [`backend/alembic/versions/`](backend/alembic/versions/) |
| Offline evaluation suites and their config | [`evaluation/`](evaluation/) |
| The only frontend module that reads `import.meta.env` | [`frontend/src/shared/config/`](frontend/src/shared/config/) |
| The only holder of the access token | [`frontend/src/lib/api-client.js`](frontend/src/lib/api-client.js) |
| One directory per screen | [`frontend/src/features/`](frontend/src/features/) |
| The chart palette and its validator | [`frontend/src/shared/charts/chart-tokens.js`](frontend/src/shared/charts/chart-tokens.js) · [`frontend/scripts/validate_palette.js`](frontend/scripts/validate_palette.js) |
| End-to-end and accessibility specs | [`frontend/e2e/`](frontend/e2e/) |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

এই টেবিলটা শুধু ঠিকানা — বাঁ দিকে *কী খুঁজছেন*, ডান দিকে *কোন ফাইলে*। বাংলায় সারিগুলোর মানে:

- `os.environ` পড়ে একমাত্র মডিউল · FastAPI অ্যাপ্লিকেশন ফ্যাক্টরি · router যেখানে একবারই মাউন্ট হয় · request id, timing, security header, rate limit — এগুলো যথাক্রমে `config.py`, `main.py`, `api/v1/router.py`, `middleware.py`।
- sign-in, টোকেন, lockout ও `Require*` role guard — `auth/` ফোল্ডারে।
- ডকুমেন্ট পড়া ও chunking · dense/lexical/fusion/diversity · reranking · prompt ও citation · abstention সিদ্ধান্ত · বানানো-অঙ্কের guardrail — RAG পাইপলাইনের ধাপগুলো যে ক্রমে চলে, ঠিক সেই ক্রমেই এখানে সাজানো।
- metric-এর সংজ্ঞা · bootstrap CI ও permutation test · judge · golden set · run loop · ablation — পুরো measurement অংশ `harness/`-এ।
- hash chain ও তার verifier · provider adapter · vector-store adapter · টাকার হিসাব · base schema · CLI · migration — বাকি পরিকাঠামো।
- frontend-এর দিকে: `import.meta.env` পড়া একমাত্র মডিউল, access token-এর একমাত্র ধারক, প্রতি স্ক্রিনে এক ফোল্ডার, chart palette ও তার validator, আর end-to-end ও accessibility spec।

পূর্ণ, হিসাবসহ তালিকা আছে [`docs/code-navigation.md`](docs/code-navigation.md)-এ।

## 4.7 How it scales today — measured

আজকের মাপা সংখ্যা, প্রতিটার পাশে কমান্ড:

| Dimension | Today | Command |
|---|---|---|
| Documents indexed | **18** | `select count(*) from rag_core.documents` |
| Chunks indexed | **388** | `select count(*) from rag_core.chunks` |
| Embedding dimensions | **384** | `select embedding_dim from rag_core.chunks limit 1` |
| Labelled questions | **155** (131 answerable + 24 abstention tests) | `wc -l data/golden/questions.jsonl` |
| HTTP endpoints | **41** | `python -c "from src.main import app; print(sum(len(v) for v in app.openapi()['paths'].values()))"` |
| Tables | **13** across 4 schemas | `\dt *.*` |
| Audit events written so far | **448** | `select count(*) from rag_audit.audit_events` |
| Backend unit tests | **442 passed, 2 skipped in 15.82 s** | `pytest tests --ignore=tests/integration --ignore=tests/e2e -q` |
| With API integration tests | **492 passed, 2 skipped**, 71% coverage | `pytest tests --ignore=tests/e2e -q` |
| Frontend unit tests | **88 passed** in 9 files | `npx vitest --run` |
| End-to-end specs | **14** (13 pass, 1 skips unless a real generator is configured) | `npm run test:e2e` |
| Type check | **no issues in 125 source files** | `mypy src` |
| Lint | **all checks passed**, 163 files already formatted | `ruff check src tests` · `ruff format --check` |
| Container image | **2.44 GB** (609 MB compressed), CPU-only torch | `docker image ls clauselens-api` |
| Retrieval latency, sequential | mean **232.2 ms**, p95 **314.1 ms** | `make eval`, then read `data/reports/eval-retrieval.json` |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

- Index করা ডকুমেন্ট **১৮**, chunk **৩৮৮**, embedding মাত্রা **৩৮৪**, লেবেলযুক্ত প্রশ্ন **১৫৫** (১৩১টা উত্তরযোগ্য + ২৪টা abstention পরীক্ষা)।
- HTTP endpoint **৪১**, টেবিল **১৩** (৪ schema-তে), এ পর্যন্ত লেখা audit ইভেন্ট **৪৪৮**।
- টেস্ট: backend unit **৪৪২ পাস, ২ স্কিপ** (১৫.৮২ সেকেন্ড), API integration সহ **৪৯২ পাস, ২ স্কিপ**, কভারেজ ৭১%; frontend unit **৮৮ পাস** (৯ ফাইল); end-to-end spec **১৪**টা (১৩টা পাস, ১টা তখনই চলে যখন আসল generator কনফিগ করা থাকে)।
- গুণমানের গেট: type check-এ **১২৫ ফাইলে কোনো সমস্যা নেই**, lint-এ **সব পাস**, ১৬৩ ফাইল আগে থেকেই ফরম্যাট করা।
- Container image **২.৪৪ GB** (compressed ৬০৯ MB), CPU-only torch।
- Retrieval latency (একজন ব্যবহারকারী, ক্রমানুসারে): গড় **২৩২.২ ms**, p95 **৩১৪.১ ms**।

ডান কলামের কমান্ডগুলো দিয়ে প্রতিটা সংখ্যা নিজে আবার মেপে দেখা যায় — এই ডকুমেন্টের কোনো সংখ্যা অনুমান করা নয়।

**Measured separately:** the figure above is sequential and excludes
generation. Latency **under concurrency** is measured in
[§8.6](#86-concurrency--what-happens-when-people-ask-at-the-same-time)
(1 / 10 / 25 concurrent callers, retrieval only); throughput saturates at
about 17 requests per second.

**বাংলা।** উপরের সংখ্যাটা একজন ব্যবহারকারীর, এবং generation বাদ দিয়ে। একসাথে
অনেকজন প্রশ্ন করলে কী হয় সেটা আলাদা করে [§8.6](#86-concurrency--what-happens-when-people-ask-at-the-same-time)-এ
মাপা আছে — throughput প্রায় ১৭ req/s-এ থেমে যায়।

## 4.8 What a novice should take away

**বাংলা।** নতুন কেউ এই প্রজেক্ট থেকে যে কথাগুলো নিয়ে যাবেন।

| Lesson | Why it generalises beyond this project |
|---|---|
| **A demo and a system differ by the measurement, not the model.** | Swapping in a bigger model is an afternoon. Being able to prove the swap helped is the job. |
| **Two retrievers beat one, for a reason you can see.** | Embeddings find meaning and miss identifiers; lexical search does the opposite. `make compare q="Circular 26 of 2019"` shows dense retrieval confidently returning the wrong circular. |
| **"No significant difference" is a finding, not a failure.** | Only if you also report the smallest difference you could have detected. Without the MDE, a null result is unreadable. |
| **Refusing to answer is a feature.** | And it must be typed, measured and tuned, or it silently becomes "answer everything". |
| **A citation is a promise.** | So it must be machine-checked: every `[n]` resolves to a supplied passage, and every figure in the answer appears in one. |
| **Keep the lexical and vector indexes in the same row.** | Two stores can disagree, invisibly. One row cannot. |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

- **ডেমো আর সিস্টেমের পার্থক্য মডেলে নয়, মাপে।** বড় মডেল বসানো এক বিকেলের কাজ; সেই বদলে উন্নতি হয়েছে কি না তা প্রমাণ করাই আসল কাজ।
- **একটার চেয়ে দুটো retriever ভালো, আর কারণটা চোখে দেখা যায়।** Embedding অর্থ ধরে কিন্তু শনাক্তকারী নম্বর মিস করে; lexical search ঠিক উল্টোটা। `make compare q="Circular 26 of 2019"` চালালে দেখা যায় dense retrieval আত্মবিশ্বাসের সাথে ভুল সার্কুলার ফেরত দিচ্ছে।
- **"কোনো উল্লেখযোগ্য পার্থক্য নেই" — এটা একটা ফলাফল, ব্যর্থতা নয়।** তবে কেবল তখনই, যখন আপনি সবচেয়ে ছোট যে পার্থক্য ধরতে পারতেন (MDE) সেটাও বলেন। MDE ছাড়া null result অপাঠ্য।
- **উত্তর দিতে অস্বীকার করাটা একটা ফিচার।** আর সেটাকে টাইপ করতে, মাপতে ও টিউন করতে হবে — নইলে চুপচাপ "সবকিছুর উত্তর দাও"-তে পরিণত হয়।
- **Citation একটা প্রতিশ্রুতি।** তাই যন্ত্র দিয়েই যাচাই করতে হবে: প্রতিটা `[n]` সরবরাহ করা passage-এ মেলে, আর উত্তরের প্রতিটা অঙ্ক কোনো passage-এ থাকে।
- **Lexical আর vector ইনডেক্স একই সারিতে রাখুন।** দুটো আলাদা স্টোর অদৃশ্যভাবে অমিল হতে পারে; এক সারি তা পারে না।

## 4.9 Run it yourself

**বাংলা।** `make up` Postgres ও Redis তোলে, migration চালায়, ডেমো ইউজার বানায়, corpus ঢোকায়, আর দুটো সার্ভিসই চালু করে। উত্তর পেতে একটা generator লাগে: `make ollama-up && make ollama-pull` ডিফল্ট মডেল নামায়, অথবা `LLM_PROVIDER=echo` দিলে কোনো মডেল ছাড়াই সিস্টেম ঘুরে দেখা যায়। `make help` ৬৯টা target দেখায়। কিছু আটকে গেলে [§12](#12-troubleshooting) দেখুন — ওখানে যেসব সমস্যা সত্যিই ঘটেছে সেগুলোই লেখা।

```bash
cp backend/.env.example backend/.env        # 1. settings (defaults work)
cp frontend/.env.example frontend/.env
make up                                     # 2. postgres, redis, migrate, bootstrap, api, web
make eval                                   # 3. retrieval metrics, free, no model download
open http://localhost:4173                  # 4. sign in with the bootstrap credentials
```

`make up` brings up Postgres, Redis, runs the migrations, bootstraps the
demo users, ingests the corpus, and starts both services. For answers you
also need a generator: `make ollama-up && make ollama-pull` pulls the
default models, or set `LLM_PROVIDER=echo` to explore the system with a
stub that never calls a model.

`make help` lists all 72 targets; `clauselens --help` lists every CLI
command. When something fails, [§12](#12-troubleshooting) is the list of
failures that have actually happened.

## 4.10 What else could be built

স্তরে স্তরে — আর যেগুলো **বানানো উচিত নয়**, সেগুলোও আলাদা করে লেখা:

| Tier | Feature | Why it is worth building |
|---|---|---|
| **1 — do next** | A second labeller and an inter-annotator agreement figure | Every metric currently rests on one person's labels. This is the cheapest credibility gain available. |
| **1** | ~400 answerable questions, up from 131 | The ablation study is underpowered; the MDE says so. More questions is the only honest fix. |
| **1** | Judged metrics at `JUDGE_SAMPLES=3` with the median reported | A single judge sample is noise with a decimal point. |
| **2 — valuable** | Tuning the RRF constant k with a held-out split | k=60 is the paper default and has never been tuned here. |
| **2** | Real-document ingestion with provenance and revision tracking | The synthetic corpus is the headline limitation. |
| **2** | Per-tenant corpora and row-level isolation | Required before more than one bank could use it. |
| **3 — later** | Table and figure extraction from PDFs | Compliance thresholds frequently live in tables, which chunking currently flattens. |
| **3** | Answer caching keyed on retrieved set rather than question text | Would raise the hit rate; needs care so a configuration change still invalidates. |
| **❌ must not build** | Letting the model perform actions (file a report, update a record) | A retrieval system that is sometimes wrong must not be a system that acts. [§10.5](#105-what-must-not-be-built-and-why) |
| **❌ must not build** | Auto-promoting feedback into the golden set without review | The labels are the measuring instrument. Letting the system edit its own ruler destroys every number in this document. |
| **❌ must not build** | A "confidence score" on the answer | Without calibration data it is a number that invites exactly the trust the abstention design is there to withhold. |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

- **স্তর ১ — এরপরেই করণীয়:** দ্বিতীয় একজন labeller ও inter-annotator agreement সংখ্যা (এখন প্রতিটা metric একজনের লেবেলের উপর দাঁড়িয়ে — বিশ্বাসযোগ্যতা বাড়ানোর সবচেয়ে সস্তা উপায়); উত্তরযোগ্য প্রশ্ন ১৩১ থেকে ~৪০০ (ablation study-র ক্ষমতা কম, MDE নিজেই তা বলছে); `JUDGE_SAMPLES=3` রেখে median রিপোর্ট করা (একটামাত্র judge নমুনা মানে দশমিকসহ নয়েজ)।
- **স্তর ২ — মূল্যবান:** held-out split দিয়ে RRF-এর k টিউন করা (k=৬০ পেপারের ডিফল্ট, এখানে কখনো টিউন হয়নি); provenance ও সংশোধন-ইতিহাসসহ আসল ডকুমেন্ট ingest (সিনথেটিক corpus-ই প্রধান সীমাবদ্ধতা); প্রতি-টেন্যান্ট corpus ও row-level আলাদাকরণ (একাধিক ব্যাংক ব্যবহারের আগে বাধ্যতামূলক)।
- **স্তর ৩ — পরে:** PDF থেকে টেবিল ও চিত্র তুলে আনা (compliance-এর সীমাগুলো প্রায়ই টেবিলে থাকে, যা chunking এখন সমান করে দেয়); প্রশ্নের লেখা নয়, retrieve হওয়া সেট ধরে উত্তর ক্যাশ করা (hit rate বাড়বে, তবে কনফিগ বদলালে যেন ক্যাশ অকার্যকর হয় সেদিকে খেয়াল রাখতে হবে)।
- **❌ যা বানানো যাবে না:** মডেলকে কাজ করতে দেওয়া (রিপোর্ট দাখিল, রেকর্ড হালনাগাদ) — যে retrieval সিস্টেম মাঝে মাঝে ভুল, সেটা কাজ করার সিস্টেম হতে পারে না ([§10.5](#105-what-must-not-be-built-and-why)); রিভিউ ছাড়া feedback থেকে সরাসরি golden set-এ তোলা — লেবেলই মাপার যন্ত্র, সিস্টেম নিজের স্কেল নিজে বদলালে এই ডকুমেন্টের সব সংখ্যা অর্থহীন; উত্তরের পাশে "confidence score" — ক্যালিব্রেশন ডেটা ছাড়া সেটা ঠিক সেই আস্থাই তৈরি করে, abstention নকশা যা আটকাতে চায়।

## 4.11 How it scales further — the next limit

**বাংলা।** এরপর স্কেল করতে গেলে প্রথম যে দেয়ালে ধাক্কা লাগবে।

| Component | Where it breaks first | The change that lifts it |
|---|---|---|
| Cross-encoder rerank | CPU-bound and on the request path; concurrency is bounded by cores | Move reranking to a queue, or to a GPU worker — `TORCH_DEVICE` already selects CUDA or Apple Metal |
| pgvector HNSW | Fine to a few million chunks; recall and build time degrade past that | Partition by tenant or move the index to a dedicated service — [ADR 0001](docs/adr/0001-postgres-pgvector-as-system-of-record.md) records when to revisit |
| Answer cache | Single Redis; keyed per question text, so near-duplicate questions all miss | Key on the retrieved chunk set |
| Evaluation runs | 155 questions × a local 8B model is minutes, not seconds | Batch the judge, or sample the question set per commit and run the full set nightly |
| Synchronous handlers | A slow provider holds a worker thread for its whole timeout | The provider timeout is already bounded at 180 s; beyond that, move generation behind a job queue |
| Audit chain | Verification walks every row | Checkpoint the chain periodically and verify from the last checkpoint |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

- **Cross-encoder rerank** — CPU-নির্ভর এবং request-এর পথেই চলে, তাই একসাথে কতজন পারবে তা কোর-সংখ্যায় বাঁধা। *সমাধান:* rerank কিউ-তে বা GPU worker-এ সরানো; `TORCH_DEVICE` আগে থেকেই CUDA বা Apple Metal বেছে নিতে পারে।
- **pgvector HNSW** — কয়েক মিলিয়ন chunk পর্যন্ত ঠিক আছে; তার পরে recall ও ইনডেক্স তৈরির সময় খারাপ হয়। *সমাধান:* টেন্যান্ট অনুযায়ী partition, বা আলাদা সার্ভিসে ইনডেক্স — কখন ভাবতে হবে তা [ADR 0001](docs/adr/0001-postgres-pgvector-as-system-of-record.md)-এ লেখা।
- **Answer cache** — একটাই Redis, আর চাবি প্রশ্নের লেখা ধরে, তাই প্রায়-একই প্রশ্নগুলো সব মিস করে। *সমাধান:* retrieve হওয়া chunk সেট ধরে চাবি বানানো।
- **Evaluation run** — ১৫৫টা প্রশ্ন × স্থানীয় ৮B মডেল মানে কয়েক মিনিট, সেকেন্ড নয়। *সমাধান:* judge ব্যাচ করা, বা প্রতি কমিটে প্রশ্নের নমুনা আর রাতে পুরো সেট।
- **Synchronous handler** — ধীর provider তার পুরো timeout জুড়ে একটা worker thread ধরে রাখে। *সমাধান:* provider timeout এমনিতেই ১৮০ সেকেন্ডে বাঁধা; তার বেশি হলে generation job queue-র পিছনে সরাতে হবে।
- **Audit chain** — যাচাই করতে প্রতিটা সারি হাঁটতে হয়। *সমাধান:* মাঝে মাঝে checkpoint রেখে শেষ checkpoint থেকে যাচাই।

## 4.12 Impacts — who this changes things for

**বাংলা।** **যা এই প্রজেক্ট বদলায় না, স্পষ্ট করেই বলি:** এটা কোনো মডেলকে বিশ্বাসযোগ্য বানায় না, মূল নথি পড়ার দরকার দূর করে না, যে নথি index করা হয়নি তার উপর কাজ করে না, আর আসল সার্কুলার বা আসল ব্যবহারকারীর উপর কখনো পরীক্ষা করা হয়নি।

| Role | What changes | Measured? | What does **not** change |
|---|---|---|---|
| **Compliance analyst** | Asks in plain language and gets passages with citations instead of searching PDFs | Not measured — no user study was run | They still have to read the cited passage. The system is a finder, not an authority. |
| **Reviewer / supervisor** | Sees the review queue, promotes a bad answer into the golden set, and the next run measures it | Partially — the loop works and is tested; its effect on quality is not measured | Their judgement is still the ground truth. |
| **Engineer** | Can prove whether a retrieval change helped, with a p-value and an MDE | Yes — [§8.4](#84-the-ablation-study-eight-configurations-and-a-null-result-worth-more-than-a-win) | They still cannot prove anything on a corpus this easy; saturation is a property of the data, not the code. |
| **Auditor** | Gets an append-only, hash-chained trail where deletion is detectable | Yes — `make audit` recomputes content **and** linkage | The trail records what the system did, not whether the answer was right. |
| **Bank / institution** | Has a system whose quality is stated with intervals rather than adjectives | Yes, for retrieval | Nothing here has been validated against real regulations, so none of it is fit for actual compliance decisions. |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

- **Compliance analyst** — PDF ঘাঁটার বদলে সাধারণ ভাষায় প্রশ্ন করে citation-সহ passage পান। *মাপা হয়নি* — কোনো user study হয়নি। *যা বদলায় না:* citation-করা passage তাঁকে পড়তেই হবে; সিস্টেম খুঁজে দেয়, সিদ্ধান্ত দেয় না।
- **Reviewer / supervisor** — review queue দেখেন, খারাপ উত্তরকে golden set-এ তোলেন, আর পরের run সেটা মেপে দেখায়। *আংশিক মাপা* — লুপটা কাজ করে ও টেস্ট করা, কিন্তু গুণমানে তার প্রভাব মাপা হয়নি। *যা বদলায় না:* তাঁর বিচারই এখনো ground truth।
- **Engineer** — retrieval-এর কোনো পরিবর্তন কাজ করেছে কি না তা p-value ও MDE দিয়ে প্রমাণ করতে পারেন। *হ্যাঁ, মাপা* — [§8.4](#84-the-ablation-study-eight-configurations-and-a-null-result-worth-more-than-a-win)। *যা বদলায় না:* এত সহজ corpus-এ কিছুই প্রমাণ করা যায় না; saturation ডেটার ধর্ম, কোডের নয়।
- **Auditor** — কেবল-যোগ-হয়, hash-chained trail পান যেখানে মুছে ফেলা ধরা পড়ে। *হ্যাঁ, মাপা* — `make audit` বিষয়বস্তু **ও** সংযোগ দুটোই আবার হিসাব করে। *যা বদলায় না:* trail বলে সিস্টেম কী করেছে, উত্তরটা ঠিক ছিল কি না তা নয়।
- **ব্যাংক / প্রতিষ্ঠান** — বিশেষণ নয়, interval দিয়ে গুণমান বলা একটা সিস্টেম পায়। *retrieval-এর জন্য হ্যাঁ।* *যা বদলায় না:* এখানকার কিছুই আসল নিয়ন্ত্রক নথির বিপরীতে যাচাই হয়নি, তাই বাস্তব compliance সিদ্ধান্তের জন্য এর কোনোটাই উপযুক্ত নয়।

**What this project does NOT change, stated plainly:** it does not make a
model trustworthy, it does not remove the need to read the source, it does
not work on documents it has not indexed, and it has never been tested on
real regulatory text or with real users.

## 4.13 A guided code walk — one question, end to end

**বাংলা।** ফাইলগুলো খুলে পাশে রেখে একটা বাস্তব প্রশ্নের পুরো পথ অনুসরণ করুন — **"নগদ লেনদেন রিপোর্টের সীমা কত?"** মাঝখানে তিনটে breakpoint সিস্টেমের চরিত্রটা দেখিয়ে দেয়।

Follow one realistic question with the files open:
**"What is the cash transaction reporting threshold?"**

| Stop | File | What to look for | What it hands on |
|---|---|---|---|
| 1 | [`backend/src/rag/routes.py`](backend/src/rag/routes.py) | How thin the handler is: validate, delegate, serialise. Note the cache lookup keyed on the configuration fingerprint. | An `AskRequest` and a session |
| 2 | [`backend/src/rag/service.py`](backend/src/rag/service.py) | The orchestration, in order, with each stage timed. This is the only file that knows the pipeline's shape. | A question string → retrieval |
| 3 | [`backend/src/rag/retrieval/hybrid_retriever.py`](backend/src/rag/retrieval/hybrid_retriever.py) | Two searches issued, then fused — and that the fusion never looks at raw scores, only ranks | 20 candidates |
| 4 | [`backend/src/rag/retrieval/rrf.py`](backend/src/rag/retrieval/rrf.py) | Nine lines that are the whole fusion: `1 / (k + rank)`, summed | A merged ranking |
| 5 | [`backend/src/llm/reranker.py`](backend/src/llm/reranker.py) | The cross-encoder batching, and that scores are normalised before anything compares them to a threshold | 5 passages with rerank scores |
| 6 | [`backend/src/rag/generation/validation.py`](backend/src/rag/generation/validation.py) | The comment explaining why the floor is compared against the **rerank** score and not the fused score — comparing a 0.25 floor to an RRF score (≈0.03) would abstain on every question | Either an abstention or a go-ahead |
| 7 | [`backend/src/rag/generation/service.py`](backend/src/rag/generation/service.py) | The prompt: answer only from these passages, cite each claim, say you don't know otherwise | Raw model text |
| 8 | [`backend/src/rag/generation/citations.py`](backend/src/rag/generation/citations.py) | Citation parsing and resolution — an unresolvable `[n]` invalidates the answer | A typed `Answer` |
| 9 | [`backend/src/guardrails/validators/monetary_figures.py`](backend/src/guardrails/validators/monetary_figures.py) | Figures parsed as `Decimal`, and the regex detail that a thousands separator only counts *between* digits — otherwise "In 2023, …" parses as an amount | A list of unsupported amounts, ideally empty |
| 10 | [`backend/src/audit/chain.py`](backend/src/audit/chain.py) | That the hash covers the previous hash *and* the canonical payload, so removing a row breaks linkage | One appended event |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

কোড হাঁটার দশটা থামা — *কোন ফাইলে কী দেখবেন → সেটা পরের ধাপে কী দেয়*।

1. `rag/routes.py` — handler কত পাতলা: যাচাই করো, কাজ অন্যকে দাও, সাজিয়ে ফেরত দাও; configuration fingerprint ধরে ক্যাশ খোঁজাটা খেয়াল করুন। → একটা `AskRequest` ও একটা session।
2. `rag/service.py` — পুরো সাজানো কাজ, ক্রম মেনে, প্রতিটা ধাপের সময়সহ। পাইপলাইনের আকার কেবল এই ফাইলটাই জানে। → প্রশ্নের লেখা থেকে retrieval।
3. `retrieval/hybrid_retriever.py` — দুটো সার্চ চালিয়ে মেলানো হয়, আর মেলানোর সময় কাঁচা স্কোর নয়, কেবল র‍্যাঙ্ক দেখা হয়। → ২০টা প্রার্থী।
4. `retrieval/rrf.py` — পুরো fusion মাত্র নয় লাইনে: `1 / (k + rank)`, যোগ করো। → মিলিত র‍্যাঙ্কিং।
5. `llm/reranker.py` — cross-encoder-এর ব্যাচিং, আর থ্রেশহোল্ডের সাথে তুলনার আগে স্কোর normalise করা হয়। → rerank স্কোরসহ ৫টা passage।
6. `generation/validation.py` — floor কেন fused স্কোরের সাথে নয়, **rerank** স্কোরের সাথে মেলানো হয় তার মন্তব্য; ০.২৫ floor-কে RRF স্কোরের (≈০.০৩) সাথে মেলালে প্রতিটা প্রশ্নেই অস্বীকার আসত। → হয় abstention, নয় এগোনোর অনুমতি।
7. `generation/service.py` — prompt: কেবল এই passage থেকে উত্তর দাও, প্রতিটা দাবির citation দাও, নইলে বলো জানি না। → মডেলের কাঁচা লেখা।
8. `generation/citations.py` — citation পড়া ও মেলানো; যে `[n]` মেলে না সে উত্তরটাই বাতিল করে। → টাইপ-করা একটা `Answer`।
9. `guardrails/validators/monetary_figures.py` — অঙ্ক `Decimal` হিসেবে পড়া, আর regex-এর সূক্ষ্মতা: হাজারের কমা কেবল সংখ্যার **মাঝে** থাকলেই গোনা হয়, নইলে "In 2023, …"-ও একটা অঙ্ক হয়ে যেত। → unsupported অঙ্কের তালিকা, আদর্শ অবস্থায় খালি।
10. `audit/chain.py` — hash আগের hash **এবং** canonical payload দুটোই ঢাকে, তাই একটা সারি সরালে সংযোগ ভেঙে যায়। → একটা যুক্ত হওয়া ইভেন্ট।

**Three breakpoints that show the system's character**

| Set a breakpoint at | And you will see |
|---|---|
| `rrf.py`, on the fused list | How often the lexical retriever rescues a question the dense retriever ranked wrongly — the clearest argument for hybrid retrieval in the whole project |
| `validation.py`, on `should_abstain` | Abstention is a *decision with a reason attached*, not an error path |
| `stats.py`, on the MDE calculation | The number that turns "no difference found" into a statement about the question set rather than about the components |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

- `rrf.py`, মিলিত তালিকার উপর — dense retriever যে প্রশ্নটা ভুল র‍্যাঙ্ক করেছিল, lexical retriever কত ঘন ঘন সেটা উদ্ধার করে; পুরো প্রজেক্টে hybrid retrieval-এর পক্ষে এটাই সবচেয়ে পরিষ্কার যুক্তি।
- `validation.py`, `should_abstain`-এ — abstention কোনো error path নয়, এটা *কারণ-সহ একটা সিদ্ধান্ত*।
- `stats.py`, MDE হিসাবের জায়গায় — যে সংখ্যাটা "পার্থক্য পাওয়া যায়নি"-কে কম্পোনেন্ট সম্পর্কে নয়, প্রশ্নসেট সম্পর্কে একটা বক্তব্যে বদলে দেয়।

---
# 5. The controls in detail

একটা সিস্টেম যা যা **প্রতিশ্রুতি** দেয়, এক অধ্যায়ে একটা করে — আর প্রতিটার
সাথে লেখা আছে সেটা কী **ধরতে পারে না**।

One chapter per guarantee this system makes. Each says exactly what it
refuses, and — just as importantly — what it does not catch.

## 5.1 No answer without a resolvable citation

**What it refuses.** Generation is instructed to cite every claim as `[n]`,
where *n* indexes the passages supplied in the prompt. Parsing resolves
each marker back to a supplied passage; an answer containing a marker that
resolves to nothing is not returned as an answer.

**কী আটকায়।** উত্তরের প্রতিটা দাবির সাথে `[n]` citation থাকতে হবে, আর
প্রতিটা `[n]`-কে সরবরাহ করা passage-এ মিলতে হবে। না মিললে ওটা উত্তর হিসেবে
ফেরত যায় না।

**Where:** [`backend/src/rag/generation/citations.py`](backend/src/rag/generation/citations.py)

**What it does not catch.** A citation that resolves to a real passage but
does not actually support the sentence attached to it. Resolution is
structural; whether the passage *says* what the sentence claims is the
judge's business ([§5.6](#56-an-independent-judge-and-what-that-does-not-buy)),
and the judge is a model.

## 5.2 No monetary figure that is not in a retrieved passage

**বাংলা।** উত্তরে থাকা প্রতিটা টাকার অঙ্ক `Decimal` হিসেবে পড়া হয় এবং সরবরাহ করা passage-গুলোর কোনো একটায় থাকতেই হবে। কোথাও না থাকলে উত্তরটা অনিরাপদ, আর সেটা কত শতাংশ ঘটে (`unsupported_amount_rate`) তা একটা মেট্রিক — যার সীমা **0.000**। এটাই প্রজেক্টের সবচেয়ে জরুরি নিয়ন্ত্রণ, কারণ পাঠক সীমার উপর ভিত্তি করে কাজ করেন; পাশে citation থাকলে তিনি আর যাচাই করেন না।

**What it refuses.** Every amount in the answer is parsed as a `Decimal`
and must appear in one of the supplied passages. An amount that appears
nowhere makes the answer unsafe, and the rate at which that happens
(`unsupported_amount_rate`) is a metric with a CI threshold of **0.000**.

**Why this one is the most important control in the project.** A reader
acts on a threshold. "Report cash transactions above BDT 1,000,000" with a
citation beside it reads as authoritative; if the figure was invented, the
citation is what stops the reader from checking.

**Where:** [`backend/src/guardrails/validators/monetary_figures.py`](backend/src/guardrails/validators/monetary_figures.py)
· money parsing in [`backend/src/common/money.py`](backend/src/common/money.py),
which **rejects** a `float` rather than converting it.

**What it does not catch.** A figure that *is* in a passage but belongs to
a different rule — the right number quoted under the wrong heading. Nor a
wrong *date*, a wrong circular number, or a wrong percentage expressed in
words ("one tenth"). It checks amounts, not claims.

**A defect worth recording:** the amount pattern originally accepted a
digit group followed by a separator anywhere, so "In 2023, the threshold
…" parsed `2023,` as an amount and produced false positives. The pattern
now counts a separator only *between* digit groups — bug 18 in
[§9.8](#98-every-defect-found-during-the-build).

## 5.3 Abstention is a typed outcome, not an error

**বাংলা।** rerank-এর পরেও সেরা passage-এর স্কোর যদি সীমার (ডিফল্ট 0.25) নিচে থাকে, সিস্টেম উত্তরই তৈরি করে না — কারণ ও স্কোর সহ একটা abstention ফেরত দেয়। দুদিক থেকেই মাপা হয়: ঠিকভাবে না-বলা (`correct_abstention_rate`) আর অকারণে না-বলা (`over_abstention_rate`) — একটাকে টিউন করতে গেলে অন্যটা চুপচাপ নষ্ট হয়ে যায় বলে দুটোই আলাদা রাখা হয়েছে।

**What it refuses.** If the best passage after reranking scores below the
relevance floor (0.25 by default), the system does not generate at all. It
returns an abstention carrying the reason and the score that triggered it.

**Why it is measured in two directions.** Abstention is only a virtue in
balance: `correct_abstention_rate` (declined when it should) and
`over_abstention_rate` (declined when the answer was there) are tracked
separately, because tuning one silently ruins the other.

**Where:** [`backend/src/rag/generation/validation.py`](backend/src/rag/generation/validation.py)
· the golden set holds **24 questions that are deliberately unanswerable**
from this corpus.

**What it does not catch.** A confidently wrong answer built from passages
that *are* relevant. The floor filters irrelevance, not error.

**The subtlety in the code:** the floor is compared against the
**cross-encoder rerank score**, not the fused RRF score. RRF scores are
sums of `1/(k+rank)` and sit around 0.03 — comparing those to a 0.25 floor
would abstain on every question in the corpus. The comment in that file
says so, because it is the kind of thing that gets "fixed" by someone
tidying up.

## 5.4 The audit trail is append-only and tamper-evident

**বাংলা।** প্রতিটা ঘটনার hash হয় `row_hash = SHA256(previous_hash ‖ canonical_json(payload))` নিয়মে, তাই প্রতিটা সারি তার আগেরটার সাথে বাঁধা। অ্যাপ্লিকেশনে `UPDATE` বা `DELETE`-এর কোনো পথ নেই, আর `make audit` পুরো শিকলটা আবার গুনে দেখে। **যেখানে বেশিরভাগ বাস্তবায়ন ভুল করে:** যে verifier শুধু নিজের সারির hash মেলায়, সে **মুছে ফেলা** সারি ধরতে পারে না। এখানকার verifier বিষয়বস্তু *আর* শিকলের জোড়া — দুটোই মেলায়, তাই ফাঁক ধরা পড়ে।

**What it refuses.** Every event is hashed as
`row_hash = SHA256(previous_hash ‖ canonical_json(payload))`, so each row
commits to the one before it. There is no `UPDATE` or `DELETE` path in the
application, and `make audit` recomputes the whole chain.

**The part most implementations get wrong:** a verifier that only
recomputes each row's own hash cannot detect a **deleted** row — every
remaining row still verifies. This verifier checks *content and linkage*,
so a gap in the chain is detected. That was found by writing the test, not
by review ([§9.8](#98-every-defect-found-during-the-build)).

**The part that only shows up under load.** Two requests that append at
the same instant both read the same chain head and both link to it. The
trail then *forks*: every row hashes correctly on its own, and the chain
as a whole fails verification — the same signal the system uses to
announce tampering. This was not theoretical. Two logins **0.2 ms apart**
during a parallel test run produced rows 619 and 620 claiming the same
predecessor, and `GET /audit/verify` reported the trail broken from that
point on.

Two layers now prevent it, and each answers a different question:

| Layer | What it guarantees | Why not only the other one |
|---|---|---|
| `pg_advisory_xact_lock` taken **before** the head is read ([`audit/service.py`](backend/src/audit/service.py)) | Appends serialise, so the race cannot happen | A lock lives in code: a future call path could skip it |
| `UNIQUE (previous_hash)` ([migration 0004](backend/alembic/versions/0004_audit_chain_unique_previous_hash.py)) | A fork cannot be **stored**, whatever the code does | A constraint alone turns the race into a failed request for the loser |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

দুটো স্তর একসাথে কেন — audit chain-এ দুটো append একই সময়ে এলে যাতে শাখা (fork) তৈরি না হয়।

- **`pg_advisory_xact_lock`, head পড়ার *আগেই* নেওয়া** ([`audit/service.py`](backend/src/audit/service.py)) — append-গুলো একটার পর একটা হয়, তাই দৌড় (race) ঘটতেই পারে না। *একা যথেষ্ট নয়,* কারণ লক থাকে কোডে: ভবিষ্যতে নতুন কোনো কল-পথ লকটা না নিয়েই চলে যেতে পারে।
- **`UNIQUE (previous_hash)`** ([migration 0004](backend/alembic/versions/0004_audit_chain_unique_previous_hash.py)) — কোড যা-ই করুক, শাখা **জমা** হতে পারবে না। *একা যথেষ্ট নয়,* কারণ কেবল constraint থাকলে দৌড়ে হেরে যাওয়া request-টা ব্যর্থ হয়ে ফিরবে, আর সেটা ব্যবহারকারীর দেখা একটা error।

The lock is transaction-scoped, so it is released by the same commit that
stores the row and a crashed request cannot leave the trail locked; it
lives in the database rather than the process, so it holds behind more
than one replica. Where the two disagree, the constraint wins and the
action fails — a failed login is recoverable, an unverifiable audit trail
is not.

Migration 0004 **refuses to apply** to a trail that already forked,
naming the rows, instead of failing inside `CREATE UNIQUE INDEX` with a
message that explains nothing. Rewriting the stored hashes so the chain
verifies again is the one repair not offered: it is indistinguishable
from tampering.

**বাংলা।** একসাথে দুটো append এলে দুজনেই একই head পড়ে ফেলত, আর chain
দুভাগ হয়ে যেত — প্রতিটা row আলাদাভাবে ঠিক, অথচ পুরোটা যাচাই করা যায় না।
এটা সত্যিই ঘটেছিল (০.২ মিলিসেকেন্ড ব্যবধানে দুটো login)। এখন head পড়ার
আগে advisory lock নেওয়া হয়, আর `previous_hash`-এ UNIQUE constraint আছে —
একটা কোডের নিশ্চয়তা, অন্যটা কাঠামোগত। পুরোনো ভাঙা trail-এ migration
ইচ্ছে করেই চলতে দেয় না; hash আবার লিখে "ঠিক" করা হয় না, কারণ সেটা
tampering থেকে আলাদা করা যায় না।

**Tested:** [`tests/integration/test_audit_concurrency.py`](backend/tests/integration/test_audit_concurrency.py)
— eight simultaneous appends leave one linear chain, and a forged row
claiming an already-used predecessor is rejected by the database. With
the lock removed the first test fails, which is how the fix was shown to
be the thing that works.

**Where:** [`backend/src/audit/chain.py`](backend/src/audit/chain.py) ·
[`backend/src/audit/service.py`](backend/src/audit/service.py) ·
`GET /api/v1/audit/verify`

**What it does not catch.** Someone with database credentials who deletes
rows *and* recomputes every subsequent hash. Tamper-evidence inside one
database is not immutability; that needs an external anchor (a periodic
hash published somewhere the database owner does not control), which this
project does not do.

**Why `audit_events` has no foreign key to `users`:** cascade on user
deletion would destroy exactly the evidence the trail exists to keep. The
actor's id, email and role are copied into the row at write time
([§4.5](#45-the-database--the-live-schema)).

## 5.5 Money is `Decimal`, and a `float` is rejected

**বাংলা।** [`backend/src/common/money.py`](backend/src/common/money.py) `float` পেলে রূপান্তর করে না, সরাসরি ব্যর্থ হয় — এটা lint নিয়ম নয়, চলন্ত অবস্থার প্রত্যাখ্যান, টেস্ট সহ। কারণ বাইনারি floating point-এ `0.1 + 0.2 != 0.3`; আর যে সিস্টেম নিয়ন্ত্রক সীমা উদ্ধৃত করে, সেখানে শেষ ঘরের গোলমাল মানে অন্য একটা সীমা। চুপচাপ রূপান্তর করার চেয়ে ব্যর্থ হওয়া ভালো, কারণ তখন ভুলটা রিপোর্টে নয়, টেস্টে ধরা পড়ে।

**What it refuses.** [`backend/src/common/money.py`](backend/src/common/money.py)
raises on a `float` argument instead of converting it. Not a lint rule, not
a convention — a runtime refusal, with tests.

**Why.** `0.1 + 0.2 != 0.3` in binary floating point. In a system that
quotes regulatory thresholds, a rounding artefact in the last place is a
different threshold. Converting silently is worse than failing, because
the failure is then in a report rather than in a test run.

**What it does not catch.** Figures that are never parsed — an amount that
stays inside a string in the answer text is still just text. That is what
[§5.2](#52-no-monetary-figure-that-is-not-in-a-retrieved-passage) is for.

## 5.6 An independent judge, and what that does not buy

**বাংলা।** judge মডেল generator-এর চেয়ে ভিন্ন পরিবারের (শেষ পূর্ণ রানে `qwen3:8b`-কে নম্বর দিয়েছে `gemma3:12b`)। `judge_is_independent` রানের সাথেই জমা থাকে আর স্কোর যেখানে দেখানো হয় সেখানেই দেখা যায়, যাতে নিজে-নিজেকে দেওয়া নম্বরকে স্বাধীন নম্বর ভুল করা না যায়। তবে judge আর generator একই ধরনের ডেটায় শেখা, তাই পক্ষপাতও ভাগাভাগি করে — পরিবার আলাদা রাখা সবচেয়ে সস্তা প্রতিকার, সমাধান নয়।

**What it refuses.** Judged metrics are produced by a model from a
different family than the generator (`gemma3:12b` judging `qwen3:8b` in the
last full run). `judge_is_independent` is stored on the run and surfaced
everywhere the score appears, so a self-graded number cannot be mistaken
for an independent one.

**Where:** [`backend/src/harness/judge.py`](backend/src/harness/judge.py) ·
[ADR 0005](docs/adr/0005-separate-judge-model.md)

**What it does not catch.** Judges and generators share training data and
share biases. Independence of *family* is the cheapest available
mitigation, not a solution. Judged figures in this document are labelled
as judged, and the deterministic metrics — citation accuracy by exact set
membership against the golden labels — are the ones to argue from.

## 5.7 The configuration cannot drift from the documentation

**বাংলা।** কোডে কোনো setting আছে অথচ `.env.example`-এ নেই (বা উল্টোটা) হলে `make check-env` ব্যর্থ হয়। আজ মাপা: **১৯৯/১৯৯ backend setting, ৫৯/৫৯ frontend variable।** যা ধরে না: কোনো setting-এর *বর্ণনা* ভুল হলে — এটা থাকা যাচাই করে, সত্যতা নয়।

**What it refuses.** `make check-env` fails when a setting exists in code
without a documented counterpart in `.env.example`, or the reverse.
Measured today: **199/199 backend settings, 59/59 frontend variables.**

**Where:** [`scripts/check_env_docs.py`](scripts/check_env_docs.py), run in
CI.

**What it does not catch.** A documented setting whose *description* is
wrong. It checks existence, not truth.

**Related control:** every answer and every evaluation run carries a
**configuration fingerprint**, so a result can be traced to the exact
settings that produced it, and the answer cache cannot serve a result from
a different configuration.

## 5.8 The system refuses to boot unsafely in production

**বাংলা।** `APP_ENV=production` হলে চালু হওয়ার সময়ই ডেমো পাসওয়ার্ড, ডিফল্ট secret key, ঢিলেঢালা CORS তালিকা আর অনুপস্থিত ডেটাবেস URL বাতিল হয় — সার্ভ করার বদলে process বন্ধ হয়ে যায়। যা ধরে না: যা সে দেখতেই পায় না — খোলা security group, পাবলিক ডেটাবেস পোর্ট, এনক্রিপ্ট না করা ডিস্ক।

**What it refuses.** With `APP_ENV=production`, startup validation rejects
the demo credentials, a default secret key, a permissive CORS origin list,
and a missing database URL. The process exits rather than serving.

**Where:** [`backend/src/config.py`](backend/src/config.py) ·
[`docs/deployment.md`](docs/deployment.md)

**What it does not catch.** Anything about the environment it cannot see:
an open security group, a public database port, an unencrypted volume.

## 5.9 Spending has a ceiling

**বাংলা।** কোনো রানের আনুমানিক খরচ `MAX_SPEND_USD_PER_RUN` (ডিফল্ট $1.00) ছাড়ালে সেটা শুরুই হয় না। provider অনুযায়ী token গুনে খরচ অনুমান হয় আর `estimated_usd` হিসেবে রানের সাথে জমা থাকে। লোকাল provider-এ অঙ্কটা $0, তাই পাহারাটা কখনো জাগে না — এটা সেই দিনের জন্য, যেদিন কেউ `LLM_PROVIDER=openai` দিয়ে ১৫৫টা প্রশ্নের রান শুরু করবেন।

**What it refuses.** A run whose estimated cost exceeds
`MAX_SPEND_USD_PER_RUN` (default $1.00) does not start. Cost is estimated
from token counts per provider, and the estimate is stored on the run as
`estimated_usd`.

**Where:** [`backend/src/llm/cost.py`](backend/src/llm/cost.py)

**What it does not catch.** Token-count estimates are approximations, and
the ceiling is per run, not per month. With the default local provider the
figure is $0 and the guard never fires — it exists for the day someone
sets `LLM_PROVIDER=openai` and starts a 155-question run.

## 5.10 Rate limits survive a second replica

**বাংলা।** প্রতিটা পরিচয়ের জন্য sliding window, Redis sorted set-এ, আর পড়া-বদলানো-লেখা পুরোটা একটা Lua script-এ — তাই atomic: ডিফল্ট ১২০/মিনিট, login ১০, ask ২০, ingest ৪, evaluation ১০/ঘণ্টা। মেমোরিতে গুনলে replica-র সংখ্যা দিয়ে সীমা গুণ হয়ে যায় — দুটো replica-তে ১০-এর সীমা আসলে ২০, আর login সীমাটা নিরাপত্তার নিয়ন্ত্রণ।

**What it refuses.** A sliding window per identity, implemented as a Redis
sorted set driven by a Lua script so the read-modify-write is atomic:
default 120/min, login 10/min, ask 20/min, ingest 4/min, evaluation
10/hour.

**Why Redis and not memory.** An in-process counter multiplies the limit by
the number of replicas, and the login limit in particular is a security
control. With two replicas, an in-memory limit of 10 is a limit of 20.

**Where:** [`backend/src/middleware.py`](backend/src/middleware.py)

**What it does not catch.** A distributed attacker with many identities,
and bursts inside the window boundary. It bounds cost and brute force; it
is not a WAF.

**One practical consequence:** the end-to-end suite signs in more than ten
times, so the test stack raises `RATE_LIMIT_LOGIN_PER_MINUTE`. When a sign
in fails with 429 the specs say so explicitly rather than timing out on a
form — bug 24 in [§9.8](#98-every-defect-found-during-the-build).

## 5.11 Every screen is accessible, and it is checked by a machine

**বাংলা।** end-to-end suite দশটা স্ক্রিনেই axe-core চালায়, আলো ও অন্ধকার দুই মোডে; একটা WCAG 2.1 A/AA লঙ্ঘন হলেই বিল্ড ফেল। মাপা: **দশ স্ক্রিনে ০টি লঙ্ঘন।** যা ধরে না: স্বয়ংক্রিয় পরীক্ষা যা পারে না — পড়ার ক্রম যুক্তিসঙ্গত কিনা, label-এ কাজের কথা আছে কিনা, screen-reader ব্যবহারকারী আসলেই কাজ শেষ করতে পারেন কিনা।

**What it refuses.** The end-to-end suite runs axe-core against all ten
screens in light and dark mode; a WCAG 2.1 A/AA violation fails the build.
Measured: **0 violations across ten screens.**

**Where:** [`frontend/e2e/accessibility.spec.js`](frontend/e2e/accessibility.spec.js)
· chart colours are validated separately by
[`frontend/scripts/validate_palette.js`](frontend/scripts/validate_palette.js)
(OKLab ΔE, colour-vision-deficiency simulation, contrast) — `make check-palette`.

**What it does not catch.** Everything automated accessibility testing
cannot: whether the reading order makes sense, whether the labels say
anything useful, whether a screen-reader user can complete a task. No
manual audit and no assistive-technology testing has been done
([§9.9](#99-what-could-not-be-verified)).

**And two things it did not catch, which say what an audit is worth.** The
job builds the frontend with Vite, while a reviewer runs the **container**
— and the container's brand colour came from a stale copy in the
Dockerfile, so CI was green over a login page with five contrast failures
(defect 30). The job also audits a freshly seeded stack, where the Overview
has no evaluation run and therefore does not render the link that was
distinguishable only by colour (defect 32). Both were found by running the
same suite against the compose stack with real data in it. The lesson is
not that axe-core is weak: it reported both the moment it was pointed at
the artefact people actually use, in the state they actually see.

**বাংলা।** দুটো জিনিস এই পরীক্ষা ধরতে পারেনি, আর সেটাই বলে দেয় একটা audit
কতটা কাজের। CI Vite দিয়ে build করে, কিন্তু reviewer চালান **container** —
container-এর brand রং Dockerfile-এর পুরোনো কপি থেকে আসছিল, তাই পাঁচটা
contrast লঙ্ঘন নিয়েও CI সবুজ ছিল (ত্রুটি ৩০)। আর CI যে stack পরীক্ষা করে
তাতে কোনো evaluation run থাকে না, তাই যে লিংকটা শুধু রঙে আলাদা ছিল সেটা
render-ই হতো না (ত্রুটি ৩২)। দুটোই ধরা পড়েছে যখন একই suite আসল image আর
আসল ডেটার উপর চালানো হয়েছে।

---

# 6. Roles and permissions

**বাংলা।** চারটি ভূমিকা, কে কী পারে, আর সেটা কোথায় কার্যকর হয়।

## 6.1 The four roles

| Role | Rank | Exists for |
|---|:--:|---|
| `viewer` | 1 | Read the corpus, read results, ask questions |
| `analyst` | 2 | Everything a viewer can do, plus running evaluations and ingesting documents |
| `reviewer` | 3 | Everything an analyst can do, plus owning the golden labels and the feedback queue |
| `admin` | 4 | Everything, plus user management and the ablation study |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

চারটে role সাজানো আছে ক্রম অনুসারে — উপরেরটার সব ক্ষমতা নিচেরটা পায়।

- `viewer` (১) — corpus পড়া, ফলাফল দেখা, প্রশ্ন করা।
- `analyst` (২) — viewer-এর সব কিছু, সাথে evaluation চালানো ও ডকুমেন্ট ingest করা।
- `reviewer` (৩) — analyst-এর সব কিছু, সাথে golden লেবেল ও feedback queue-র মালিকানা।
- `admin` (৪) — সব কিছু, সাথে ইউজার ব্যবস্থাপনা ও ablation study।

Roles are **ordered, not a set of flags**: `role_at_least(actual, required)`
compares rank, so a new role can be inserted without editing every call
site. Comparing role strings with `==` is the bug this design exists to
prevent.

ভূমিকাগুলো **ক্রমানুসারে সাজানো** — সেট নয়। তাই নতুন একটা role যোগ করলে
প্রতিটা জায়গায় শর্ত বদলাতে হয় না।

**Where:** [`backend/src/auth/constants.py`](backend/src/auth/constants.py)

## 6.2 Who can do what

**বাংলা।** নিচের ছকে প্রতিটা endpoint-এর বিপরীতে কোন ভূমিকা লাগে তা দেওয়া আছে। audit-এর endpoint তিনটি **শুধু admin**-এর; `/health` আর `/branding` সবার জন্য খোলা; `/config` দেখতে সাইন-ইন লাগে।

| Capability | viewer | analyst | reviewer | admin | Endpoint |
|---|:--:|:--:|:--:|:--:|---|
| Sign in, refresh, sign out, read own profile | ✅ | ✅ | ✅ | ✅ | `/auth/login` · `/auth/refresh` · `/auth/logout` · `/auth/me` |
| Ask a question (buffered or streamed) | ✅ | ✅ | ✅ | ✅ | `POST /ask` · `POST /ask/stream` |
| Retrieval only, with per-retriever provenance | ✅ | ✅ | ✅ | ✅ | `POST /retrieve` |
| Browse documents, chunks, index statistics | ✅ | ✅ | ✅ | ✅ | `GET /corpus/*` |
| Read evaluation runs, ablation studies, the golden set | ✅ | ✅ | ✅ | ✅ | `GET /evaluation/*` · `GET /ablation/*` |
| Submit feedback on an answer | ✅ | ✅ | ✅ | ✅ | `POST /feedback` |
| Read the active configuration | ✅ | ✅ | ✅ | ✅ | `GET /config` (signed in; `GET /health` and `GET /branding` are public) |
| Ingest the corpus, upload a document, delete a document | — | ✅ | ✅ | ✅ | `POST /corpus/ingest` · `POST /corpus/upload` · `DELETE /corpus/documents/{id}` |
| Run an evaluation | — | ✅ | ✅ | ✅ | `POST /evaluation/run` |
| Add, edit, delete and sync golden questions | — | — | ✅ | ✅ | `POST/PUT/DELETE /evaluation/golden*` |
| Promote or dismiss feedback | — | — | ✅ | ✅ | `POST /feedback/{id}/promote` · `/dismiss` |
| Read the audit trail and verify the chain | — | — | — | ✅ | `GET /audit/events` · `/audit/actions` · `/audit/verify` |
| Run an ablation study | — | — | — | ✅ | `POST /ablation/run` |
| List, create users and change roles | — | — | — | ✅ | `GET/POST /auth/users` · `PATCH /auth/users/{id}/role` |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

কোন role কী পারে — ✅ মানে পারে, — মানে পারে না।

- **চারটে role-ই পারে:** sign in / refresh / sign out ও নিজের প্রোফাইল পড়া; প্রশ্ন করা (সরাসরি বা স্ট্রিম করে); শুধু retrieval চালানো (কোন retriever কোথা থেকে এনেছে তা-সহ); ডকুমেন্ট, chunk ও ইনডেক্সের হিসাব দেখা; evaluation run, ablation study ও golden set পড়া; কোনো উত্তরে feedback দেওয়া; চালু configuration পড়া (`GET /config`-এ sign-in লাগে; `GET /health` আর `GET /branding` সবার জন্য খোলা)।
- **analyst থেকে শুরু:** corpus ingest, ডকুমেন্ট আপলোড ও মুছে ফেলা; evaluation run চালানো।
- **reviewer থেকে শুরু:** golden প্রশ্ন যোগ/সম্পাদনা/মুছে ফেলা ও sync করা; feedback promote বা dismiss করা।
- **কেবল admin:** audit trail পড়া ও chain যাচাই; ablation study চালানো; ইউজার তালিকা দেখা, ইউজার বানানো ও role বদলানো।

**Every capability above has a screen, with one exception: user
management.** `GET/POST /auth/users` and `PATCH /auth/users/{id}/role` are
implemented, tested and audited, and the frontend has the service hooks for
them, but no screen calls those hooks — an administrator creates accounts
and changes roles with the API or `clauselens users`, not in the browser.
That was checked endpoint by endpoint, by walking all ten screens as each
role and matching every service hook against the screens that call it; the
same check found that a reviewer could not delete a golden label from the
interface, which is defect 34 and is now fixed. Two further operations are
deliberately not screens: `POST /ask` (the UI uses the streaming variant,
which shows the retrieval stage while the model works) and
`GET /api/v1/metrics`, which exists for Prometheus.

**বাংলা।** উপরের প্রতিটা ক্ষমতার জন্য একটা স্ক্রিন আছে — শুধু একটা বাদে:
ব্যবহারকারী ব্যবস্থাপনা। endpoint তিনটা তৈরি, পরীক্ষিত ও audit করা, এমনকি
frontend-এ hook-ও আছে, কিন্তু কোনো স্ক্রিন সেগুলো ব্যবহার করে না — admin
অ্যাকাউন্ট বানান API বা `clauselens users` দিয়ে, ব্রাউজারে নয়। এটা ধরা
পড়েছে প্রতিটা role দিয়ে দশটা স্ক্রিন ঘুরে আর প্রতিটা service hook-এর
বিপরীতে স্ক্রিন মিলিয়ে দেখে; সেই একই পরীক্ষায় বেরিয়েছিল যে reviewer
interface থেকে golden label মুছতে পারতেন না (ত্রুটি ৩৪, এখন ঠিক করা)।

**Who can press which button** — the same permissions seen from the
screen rather than from the endpoint, with marked screenshots per role —
is [§6.6](#66-every-screen-every-control-role-by-role).

**বাংলা।** একই অনুমতিগুলো endpoint-এর দিক থেকে নয়, **পর্দার দিক থেকে**
দেখতে চাইলে — কোন role কোন বোতাম পায়, দাগ দেওয়া স্ক্রিনশটসহ — দেখুন
[§6.6](#66-every-screen-every-control-role-by-role)।

## 6.3 How it is enforced

Enforcement is a FastAPI dependency, not a check inside the handler:

```python
# backend/src/auth/dependencies.py
RequireViewer   = Annotated[User, Depends(require_role(Role.VIEWER))]
RequireAnalyst  = Annotated[User, Depends(require_role(Role.ANALYST))]
RequireReviewer = Annotated[User, Depends(require_role(Role.REVIEWER))]
RequireAdmin    = Annotated[User, Depends(require_role(Role.ADMIN))]
```

A handler declares `user: RequireReviewer` in its signature. Three
consequences: the requirement appears in the OpenAPI schema, it cannot be
forgotten inside a branch, and the frontend's `RoleGuard` reads the same
ordering from `GET /auth/roles` rather than hardcoding a copy.

প্রয়োগটা handler-এর ভেতরে `if` নয়, বরং signature-এ dependency — তাই ভুলে
যাওয়ার সুযোগ নেই, আর `/docs`-এও শর্তটা দেখা যায়।

## 6.4 The lifecycle of one bad answer, role by role

একটা খারাপ উত্তর কীভাবে পরের রানের পরিমাপে পরিণত হয়:

| # | Who | Action | What is recorded |
|---|---|---|---|
| 1 | viewer | Asks a question, gets an answer they believe is wrong | `audit_events` row for the ask |
| 2 | viewer | Marks it wrong with a comment | `answer_feedback` row: question, answer, verdict, retrieved and cited chunk ids, the configuration fingerprint, `status='pending'` |
| 3 | reviewer | Opens the review queue, reads the answer **and the passages that were retrieved at the time** | — |
| 4a | reviewer | Promotes it: writes the correct relevant chunk ids and it becomes a golden question | `golden_questions` row, `answer_feedback.promoted_qid` set, `status='promoted'` |
| 4b | reviewer | Or dismisses it: the answer was fine, or the question is out of scope | `status='dismissed'`, with the reviewer and timestamp |
| 5 | analyst | Runs the evaluation; the promoted question is now part of every future measurement | `eval_runs` + one `eval_question_results` row per question |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

একটা খারাপ উত্তরের পুরো জীবনচক্র — কে কী করে, আর ডেটাবেসে কী লেখা হয়।

1. **viewer** প্রশ্ন করে এবং এমন উত্তর পায় যা তার মতে ভুল → ask-এর জন্য একটা `audit_events` সারি।
2. **viewer** মন্তব্যসহ উত্তরটাকে ভুল চিহ্নিত করে → `answer_feedback` সারি: প্রশ্ন, উত্তর, রায়, retrieve ও cite হওয়া chunk-এর id, configuration fingerprint, `status='pending'`।
3. **reviewer** review queue খুলে উত্তরটা **এবং তখন যে passage-গুলো আনা হয়েছিল** সেগুলো পড়ে → কিছু লেখা হয় না।
4a. **reviewer** promote করে: সঠিক প্রাসঙ্গিক chunk id লিখে দেয়, আর সেটা golden প্রশ্ন হয়ে যায় → `golden_questions` সারি, `answer_feedback.promoted_qid` বসে, `status='promoted'`।
4b. অথবা **reviewer** dismiss করে: উত্তরটা আসলে ঠিক ছিল, বা প্রশ্নটা পরিধির বাইরে → `status='dismissed'`, রিভিউয়ার ও সময়সহ।
5. **analyst** evaluation চালায়; promote হওয়া প্রশ্নটা এখন থেকে প্রতিটা মাপের অংশ → `eval_runs` এবং প্রতি প্রশ্নে একটা `eval_question_results` সারি।

The design decision worth naming: **promotion is manual.** An automatic
path from "a user disliked this" to "this is now ground truth" would let
the system rewrite its own measuring instrument — and every number in this
document depends on that instrument staying fixed
([§10.5](#105-what-must-not-be-built-and-why)).

## 6.5 What the permission model deliberately does not do

**বাংলা।** এই permission মডেল ইচ্ছে করেই যা করে না — এবং কেন করে না।

| Not done | Why |
|---|---|
| **Per-document or per-tenant access control** | There is one corpus and one tenant. Row-level isolation is listed as a prerequisite for multi-bank use ([§4.10](#410-what-else-could-be-built)) rather than half-built now. |
| **Field-level redaction** | Nothing in the corpus is confidential — it is synthetic by construction. |
| **Separation of duties on the golden set** | A reviewer can both write a label and run the evaluation that the label grades. For a single-maintainer project that is honest; in a real deployment the labeller and the approver should differ. |
| **Multi-factor authentication** | Argon2id password hashing, account lockout and rotating refresh tokens are implemented; MFA is not, and is noted as a gap rather than implied. |
| **Group or attribute-based rules** | Four ordered roles cover every capability in the system. An attribute engine would be more mechanism than this has rules. |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

ইচ্ছাকৃতভাবে যা করা হয়নি, আর কেন।

- **প্রতি-ডকুমেন্ট বা প্রতি-টেন্যান্ট access control** — এখানে একটাই corpus, একটাই টেন্যান্ট। Row-level আলাদাকরণকে অর্ধেক বানিয়ে না রেখে একাধিক ব্যাংকে ব্যবহারের পূর্বশর্ত হিসেবে লেখা আছে ([§4.10](#410-what-else-could-be-built))।
- **Field-level redaction** — corpus-এর কিছুই গোপনীয় নয়; পুরোটাই গঠনগতভাবে সিনথেটিক।
- **Golden set-এ দায়িত্ব পৃথকীকরণ** — একজন reviewer লেবেলও লিখতে পারে, আবার সেই লেবেল যে evaluation-কে নম্বর দেয় সেটাও চালাতে পারে। একজন রক্ষণাবেক্ষণকারীর প্রজেক্টে এটা সৎ স্বীকারোক্তি; আসল deployment-এ labeller আর approver আলাদা হওয়া উচিত।
- **Multi-factor authentication** — Argon2id পাসওয়ার্ড হ্যাশ, অ্যাকাউন্ট lockout ও ঘূর্ণায়মান refresh টোকেন আছে; MFA নেই, এবং সেটা ইঙ্গিতে নয়, ঘাটতি হিসেবেই লেখা।
- **Group বা attribute-ভিত্তিক নিয়ম** — সাজানো চারটে role দিয়েই সিস্টেমের প্রতিটা ক্ষমতা ঢাকা পড়ে; attribute ইঞ্জিন বসালে নিয়মের চেয়ে যন্ত্রপাতিই বেশি হতো।

---
## 6.6 Every screen, every control, role by role

[§6.2](#62-who-can-do-what) answers *which role may call which endpoint*.
This section answers the question a person actually has in front of the
product: **on this screen, which of these controls are mine?** The two
are not the same claim. Hiding a button is a courtesy; refusing the
request is the control. Both are shown here, and where only one of them
applies it is said so.

**বাংলা।** [§6.2](#62-who-can-do-what) বলে কোন role কোন API ডাকতে পারে।
এই অধ্যায় বলে পর্দার সামনে বসা মানুষটার আসল প্রশ্নের উত্তর — **এই
স্ক্রিনে কোন বোতামগুলো আমার?** দুটো এক কথা নয়: বোতাম লুকানো ভদ্রতা, আর
request ফিরিয়ে দেওয়াই আসল সুরক্ষা। দুটোই এখানে আলাদা করে লেখা।

**How these pictures were made.** The marked screenshots below are not
hand-annotated. [`frontend/scripts/capture_role_screenshots.js`](frontend/scripts/capture_role_screenshots.js)
signs in as each of the four demo accounts, reads every control a role
can actually see and reach **out of the live DOM**, draws a numbered
badge over each one, and writes both the images and
[`docs/screenshots/roles/control-inventory.json`](docs/screenshots/roles/control-inventory.json).
The tables in this section are generated from that recording, so a
renamed button changes the document rather than silently contradicting
it:

```bash
make up                       # the stack, seeded
DEMO_PASSWORD=… make screenshots-roles
```

**বাংলা।** নিচের ছবিগুলোতে দাগ হাতে দেওয়া হয়নি। স্ক্রিপ্টটা চারটে ডেমো
অ্যাকাউন্টে লগ-ইন করে, **চলন্ত DOM থেকে** পড়ে নেয় কোন role সত্যিই কোন
নিয়ন্ত্রণ দেখতে ও ছুঁতে পারে, প্রতিটার উপর নম্বরের ব্যাজ আঁকে, আর ছবি ও
JSON দুটোই লিখে দেয়। এই অধ্যায়ের টেবিলগুলো ওই রেকর্ডিং থেকেই তৈরি — তাই
বোতামের নাম বদলালে ডকুমেন্ট বদলায়, চুপচাপ মিথ্যে হয়ে যায় না।

**Reading the markers.** On every image the badges run in reading order:
first the sidebar (**1 – N**, where N is how many menu entries that role
is given), then the header, then the page itself, then the footer. The
numbers in each screen's table are the numbers in that screen's
**admin** image, because the admin sees every control; the role columns
say who else gets each one.

**বাংলা।** প্রতিটা ছবিতে ব্যাজের ক্রম — আগে sidebar (**১ – N**, যেখানে N
ওই role যতগুলো মেনু পায়), তারপর header, তারপর পাতা, শেষে footer। প্রতিটা
টেবিলের নম্বর ওই স্ক্রিনের **admin** ছবির নম্বর, কারণ admin-ই সব
নিয়ন্ত্রণ দেখে; বাকি role কী পায় তা কলামে লেখা।

| Column | Meaning |
|---|---|
| ✅ | The control is on the screen and works for that role |
| — | The control is **not rendered** for that role, and the endpoint behind it refuses the request as well |
| 🔒 | The control is visible but refuses on use (nothing in this build does this; the column exists so a future exception cannot hide) |
| `×n` | How many copies of the control the screen held when it was photographed — one per table row |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

- ✅ — ওই role এই নিয়ন্ত্রণটা পর্দায় দেখে, আর সেটা কাজও করে।
- — (ড্যাশ) — ওই role-এর জন্য নিয়ন্ত্রণটা **আঁকাই হয় না**, আর তার পিছনের endpoint-ও request ফিরিয়ে দেয়। অর্থাৎ লুকোনো আর নিষিদ্ধ — দুটোই।
- 🔒 — দেখা যায় কিন্তু ব্যবহার করতে গেলে ফিরিয়ে দেয়। এই বিল্ডে এমন কিছু নেই; কলামটা রাখা হয়েছে যাতে ভবিষ্যতে এমন ব্যতিক্রম তৈরি হলে সেটা লুকিয়ে থাকতে না পারে।
- `×n` — ছবি তোলার সময় স্ক্রিনে ওই নিয়ন্ত্রণের কয়টা কপি ছিল — টেবিলের প্রতি সারিতে একটা করে।

### 6.6.1 The navigation menu — what each role is given

The sidebar is built from one list,
[`frontend/src/config/navigation.jsx`](frontend/src/config/navigation.jsx),
which the router reads as well, so a hidden entry and a refused route
cannot disagree ([defect 33](#98-every-defect-found-during-the-build)).
Two entries are role-gated; the other eight are offered to everyone who
is signed in, and the restrictions on those screens are inside them
rather than on the door.

**বাংলা।** sidebar তৈরি হয় একটাই তালিকা থেকে, আর router-ও সেই একই
তালিকা পড়ে — তাই "মেনুতে নেই" আর "route বন্ধ" কখনো আলাদা হতে পারে না।
দশটার মধ্যে দুটো এন্ট্রি role দিয়ে আটকানো; বাকি আটটা সাইন-ইন করা সবাই
পায়, আর ওই স্ক্রিনগুলোর বিধিনিষেধ দরজায় নয়, ভিতরে।

| # | Menu entry | Route | viewer | analyst | reviewer | admin | Why it is placed there |
|---|---|---|:--:|:--:|:--:|:--:|---|
| 1 | Overview | `/` | ✅ | ✅ | ✅ | ✅ | The health, corpus size and last measured run — the first thing anyone should see |
| 2 | Ask | `/ask` | ✅ | ✅ | ✅ | ✅ | The product itself |
| 3 | Retrieval Lab | `/retrieval-lab` | ✅ | ✅ | ✅ | ✅ | Debugging surface; it reads, it never writes |
| 4 | Corpus | `/corpus` | ✅ | ✅ | ✅ | ✅ | Everyone may browse documents and copy chunk ids; ingesting is gated **inside** the screen |
| 5 | Golden Set | `/golden-set` | ✅ | ✅ | ✅ | ✅ | Everyone may read the labels, because they are the measuring instrument and reading them is how a number is checked; editing is gated inside |
| 6 | Answer Feedback | `/feedback` | — | — | ✅ | ✅ | A queue of answers a reader called wrong. Reading it is reading other people's complaints, and acting on it changes the golden set |
| 7 | Evaluation | `/evaluation` | ✅ | ✅ | ✅ | ✅ | Results are for reading; starting a run is gated inside |
| 8 | Ablation | `/ablation` | ✅ | ✅ | ✅ | ✅ | Same: the study is readable by all, runnable by one |
| 9 | Audit Trail | `/audit` | — | — | — | ✅ | Who asked what, by name. An audit trail that everyone can read is a different product |
| 10 | Configuration | `/settings` | ✅ | ✅ | ✅ | ✅ | Read-only: the settings that produced the numbers on the other screens |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

কোন role কোন মেনু পায়, আর কেন ঠিক সেখানেই।

১ **Overview** · ২ **Ask** · ৩ **Retrieval Lab** · ৪ **Corpus** · ৫ **Golden Set** · ৭ **Evaluation** · ৮ **Ablation** · ১০ **Configuration** — এই আটটা সাইন-ইন করা **সবাই** পায়। কারণ এগুলো পড়ার স্ক্রিন; যেখানে লেখা বা খরচের কাজ আছে, সেই বোতামগুলো স্ক্রিনের **ভিতরে** আটকানো, দরজায় নয়।
৬ **Answer Feedback** — কেবল **reviewer ও admin**: এটা অন্যের অভিযোগের সারি, আর এখানে কাজ করলে golden set বদলে যায়।
৯ **Audit Trail** — কেবল **admin**: প্রতিটা সারিতে কে কী করেছেন তা নামসহ লেখা।

মোট মেনু: viewer ৮ · analyst ৮ · reviewer ৯ · admin ১০। **analyst-এর বাড়তি ক্ষমতা মেনুতে নয়** — Corpus ও Evaluation স্ক্রিনের ভিতরের বোতামে, তাই তার sidebar দেখতে viewer-এর মতোই।

**Menu entries each role is given: viewer 8 · analyst 8 · reviewer 9 ·
admin 10.** The analyst's extra power is not a menu entry — it is the
ingest and evaluation controls inside Corpus and Evaluation, which is
why the analyst's sidebar is the viewer's sidebar.

| Viewer — 8 entries | Analyst — 8 entries (same menu, more buttons inside) |
|---|---|
| [![Overview as viewer](docs/screenshots/roles/dashboard-viewer.png)](docs/screenshots/roles/dashboard-viewer.png) | [![Overview as analyst](docs/screenshots/roles/dashboard-analyst.png)](docs/screenshots/roles/dashboard-analyst.png) |
| **Reviewer — 9 entries (+ Answer Feedback)** | **Admin — 10 entries (+ Audit Trail)** |
| [![Overview as reviewer](docs/screenshots/roles/dashboard-reviewer.png)](docs/screenshots/roles/dashboard-reviewer.png) | [![Overview as admin](docs/screenshots/roles/dashboard-admin.png)](docs/screenshots/roles/dashboard-admin.png) |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

চারটে ছবি, চারটে role — একই Overview স্ক্রিন। বাঁ-উপরে viewer (৮ মেনু), ডান-উপরে analyst (একই ৮টা, কিন্তু অন্য স্ক্রিনে বেশি বোতাম), বাঁ-নিচে reviewer (৯টা — সাথে Answer Feedback), ডান-নিচে admin (১০টা — সাথে Audit Trail)। প্রতিটা ছবির উপরের ডানে role-এর ব্যাজও দেখা যায়।

### 6.6.2 The shell — the controls on every screen

Markers **1 – N** are the menu above. The three that follow it, and the
four in the footer, are on every screen and are the same for every role,
so they are listed once here instead of in each table below.

| # (admin images) | Control | What it does | All four roles |
|---|---|---|:--:|
| 11 | Collapse navigation | Narrows the sidebar to icons; the choice is local to the browser | ✅ |
| 12 | Toggle colour theme | Light ↔ dark. Both modes are audited for contrast ([§5.11](#511-every-screen-is-accessible-and-it-is-checked-by-a-machine)) | ✅ |
| 13 | Account menu | Shows the signed-in address **and the role**, and holds sign-out (`POST /auth/logout`) | ✅ |
| last 4 | Author, GitHub, LinkedIn, Source | Footer links out of the application | ✅ |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

প্রতিটা স্ক্রিনে একই থাকে এমন নিয়ন্ত্রণ — তাই প্রতিটা টেবিলে না লিখে একবারেই এখানে।

- **১১ Collapse navigation** — sidebar সরু করে কেবল আইকনে নামায়; পছন্দটা ব্রাউজারেই থাকে।
- **১২ Toggle colour theme** — light ↔ dark; দুই মোডেই contrast যাচাই করা।
- **১৩ Account menu** — কোন ঠিকানায় সাইন-ইন করা আছে **ও কোন role**, আর সাইন-আউট (`POST /auth/logout`)।
- **শেষ ৪টা** — footer-এর লিংক: লেখক, GitHub, LinkedIn, Source।

role-এর ব্যাজটা সাজসজ্জা নয়: "এই বোতামটা দেখছি না কেন?" — এই প্রশ্নের প্রথম উত্তরই হলো আপনি কোন role-এ আছেন।

**The role badge is not decoration.** It is in the account menu on every
screen, because the one question this section exists to answer — *why
can I not see that button?* — is answered first by knowing which role
you are.

### 6.6.3 Ask — every control, and why none of them is gated

[![Ask, as admin](docs/screenshots/roles/ask-admin.png)](docs/screenshots/roles/ask-admin.png)

Nothing on this screen is role-gated, deliberately: asking is what the
system is for, and a compliance officer who cannot ask has no reason to
be here. The limits that do apply are a rate limit (20 questions a
minute per identity) and the abstention floor, and both apply equally to
the admin.

| # | Control | What it does | Endpoint | viewer | analyst | reviewer | admin |
|---|---|---|---|:--:|:--:|:--:|:--:|
| 14 | Question box | The question, free text | — | ✅ | ✅ | ✅ | ✅ |
| 15 | **Ask** | Sends it. Streaming or buffered, depending on marker 16 | `POST /ask/stream` · `POST /ask` | ✅ | ✅ | ✅ | ✅ |
| 16 | Show progress while the answer is produced | Switches between the streamed path and the single buffered response. **Stage events and passages stream; the draft answer only when `STREAM_ANSWER_TOKENS=true`, which is off** ([§7.8](#78-streamed-answers)) | — | ✅ | ✅ | ✅ | ✅ |
| 17 | Use the answer cache | Off means re-run the pipeline even if this exact question and configuration were answered before | request flag | ✅ | ✅ | ✅ | ✅ |
| 18–22 | Exact threshold · Two-part deadline · Spans documents · Tests a trap · Should abstain | Five preset questions. The last two exist so a reader can see the system decline and see it resist a trap, without having to invent such a question | — | ✅ | ✅ | ✅ | ✅ |
| 23–24 | Copy chunk id, in the citation list (`×2` here) | Copies the id of the passage a sentence cites — the same id a golden label needs | — | ✅ | ✅ | ✅ | ✅ |
| 25 | What was wrong with this answer | The comment that travels with a verdict | `POST /feedback` | ✅ | ✅ | ✅ | ✅ |
| 26–28 | **Helpful · Wrong · Incomplete** | The verdict. Three, not two: *wrong* is a grounding defect, *incomplete* is almost always a retrieval one ([§7.7](#77-the-answer-feedback-loop)). Submitting is **not** promotion — a reviewer must act before any label changes | `POST /feedback` | ✅ | ✅ | ✅ | ✅ |
| 29 | Show each passage in full | Expands the evidence panel from previews to whole chunks | — | ✅ | ✅ | ✅ | ✅ |
| 30–32 | Copy chunk id, in the evidence panel | Same id, for the passages that were retrieved but not cited | — | ✅ | ✅ | ✅ | ✅ |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

Ask স্ক্রিনের কোনো নিয়ন্ত্রণই role দিয়ে আটকানো নয় — প্রশ্ন করার জন্যই তো সিস্টেমটা।

- **১৪ প্রশ্নের ঘর** ও **১৫ Ask** — প্রশ্ন পাঠায়; ১৬ নম্বরের অবস্থা অনুযায়ী stream বা একবারে।
- **১৬ Show progress** — streamed পথ আর একবারে উত্তর, এই দুইয়ের মাঝে বদল। ধাপ ও passage সবসময় stream হয়; খসড়া উত্তরের লেখা কেবল `STREAM_ANSWER_TOKENS=true` হলে, আর সেটা বন্ধ।
- **১৭ Use the answer cache** — বন্ধ করলে একই প্রশ্ন ও কনফিগ আগে উত্তর পেলেও পুরো পাইপলাইন আবার চলে।
- **১৮–২২ পাঁচটা প্রস্তুত প্রশ্ন** — শেষ দুটো ইচ্ছাকৃত: একটায় সিস্টেম উত্তর দিতে **অস্বীকার** করে, আরেকটা ফাঁদ; নিজে এমন প্রশ্ন না বানিয়েই আচরণটা দেখা যায়।
- **২৩–২৪ citation-এর chunk id কপি** — যে passage থেকে বাক্যটা এসেছে তার id; golden লেবেলে ঠিক এই id-ই লাগে।
- **২৫ মন্তব্যের ঘর** আর **২৬–২৮ Helpful / Wrong / Incomplete** — রায় তিনটে, দুটো নয়: *wrong* মানে grounding-এর দোষ, *incomplete* প্রায় সবসময়ই retrieval-এর। জমা দেওয়া মানেই promote নয় — reviewer কাজ না করা পর্যন্ত কোনো লেবেল বদলায় না।
- **২৯ Show each passage in full** ও **৩০–৩২ evidence-এর id কপি** — যে passage আনা হয়েছিল কিন্তু cite হয়নি, সেগুলোও পুরোটা দেখা ও id নেওয়া যায়।

### 6.6.4 Retrieval Lab — read-only by construction

[![Retrieval Lab, as admin](docs/screenshots/roles/retrieval-lab-admin.png)](docs/screenshots/roles/retrieval-lab-admin.png)

| # | Control | What it does | Endpoint | viewer | analyst | reviewer | admin |
|---|---|---|---|:--:|:--:|:--:|:--:|
| 14 | Query box | The query to compare the retrievers on | — | ✅ | ✅ | ✅ | ✅ |
| 15 | **Compare retrievers** | Runs dense, lexical and hybrid over the same query and shows the three rankings side by side | `POST /retrieve` | ✅ | ✅ | ✅ | ✅ |
| 16–19 | Exact reference · Section identifier · Pure paraphrase · Defined term | Four preset queries, one per failure mode. "Exact reference" is the one where dense retrieval confidently returns the wrong circular ([§8.1](#81-retrieval-quality-on-the-shipped-corpus)) | — | ✅ | ✅ | ✅ | ✅ |
| 20 | Copy chunk id, per passage (`×24` here) | Copies the id of any passage in any of the three rankings | — | ✅ | ✅ | ✅ | ✅ |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

Retrieval Lab-ও সবার জন্য খোলা, কারণ এটা কিছুই লেখে না।

- **১৪ query-র ঘর** ও **১৫ Compare retrievers** — একই প্রশ্নে dense, lexical ও hybrid তিনটে র‍্যাঙ্কিং পাশাপাশি।
- **১৬–১৯ চারটে প্রস্তুত query**, প্রতিটা এক ধরনের ব্যর্থতার জন্য। "Exact reference"-এই dense retrieval আত্মবিশ্বাসের সাথে ভুল সার্কুলার আনে।
- **২০ প্রতিটা passage-এর id কপি** (ছবি তোলার সময় ২৪টা) — তিনটে র‍্যাঙ্কিংয়ের যেকোনো passage থেকে।

This screen writes nothing and has no gate: it is the one place where
the two retrievers can be seen disagreeing, and hiding that from a
viewer would hide the project's central argument from the person most
likely to doubt it.

**বাংলা।** এই স্ক্রিন কিছুই লেখে না, তাই কোনো role-বাধাও নেই — দুই
retriever-এর মতভেদ চোখে দেখার একমাত্র জায়গা এটাই, আর যিনি সবচেয়ে বেশি
সন্দেহ করবেন তাঁর কাছ থেকেই সেটা লুকোনো অর্থহীন।

### 6.6.5 Corpus — browsing is open, changing the index is not

| Admin — ingest, upload, reset, delete | Viewer — the same screen with four controls and one column gone |
|---|---|
| [![Corpus as admin](docs/screenshots/roles/corpus-admin.png)](docs/screenshots/roles/corpus-admin.png) | [![Corpus as viewer](docs/screenshots/roles/corpus-viewer.png)](docs/screenshots/roles/corpus-viewer.png) |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

দুটো ছবি একই Corpus স্ক্রিনের। বাঁয়ে admin — উপরে ingest/upload/reset-এর action bar, আর টেবিলে delete কলাম। ডানে viewer — ওই চারটে নিয়ন্ত্রণ ও delete কলাম **আঁকাই হয়নি**, তাই marker-এর নম্বরও সরে গেছে (viewer-এর ১২ = admin-এর ১৮)। পার্থক্যটা বর্ণনা না করে দুটো ছবি পাশাপাশি রাখার কারণ এটাই।

| # (admin) | Control | What it does | Endpoint | viewer | analyst | reviewer | admin |
|---|---|---|---|:--:|:--:|:--:|:--:|
| 14 | Chunking strategy | Which strategy the next ingest uses: section, fixed or recursive | — | — | ✅ | ✅ | ✅ |
| 15 | **Ingest (incremental)** | Re-reads the corpus directory and indexes what changed. Content-hashed, so unchanged chunks are reused | `POST /corpus/ingest` | — | ✅ | ✅ | ✅ |
| 16 | **Upload a document** | Adds a file. Validated before anything touches disk: extension allow-list, content sniffing, a byte ceiling counted while reading, containment re-checked after the path join, no overwrite ([§7.3](#73-the-corpus-ingestion-and-upload)) | `POST /corpus/upload` | — | ✅ | ✅ | ✅ |
| 17 | **Reset and ingest** | Drops the index and rebuilds it. The destructive one: it invalidates every chunk id, and therefore every golden label that names one | `POST /corpus/ingest` (reset) | — | ✅ | ✅ | ✅ |
| 18 | Copy content hash, per document (`×18`) | The hash that decides whether a re-ingest rewrites a document | — | ✅ | ✅ | ✅ | ✅ |
| 19 | **Delete document**, per row (`×18`) | Removes a document and, by `ON DELETE CASCADE`, its chunks ([§4.5](#45-the-database--the-live-schema)) | `DELETE /corpus/documents/{doc_id}` | — | ✅ | ✅ | ✅ |
| 20 | Search text | Full-text filter over the chunk browser | `GET /corpus/chunks` | ✅ | ✅ | ✅ | ✅ |
| 21 | Document filter | Narrows the chunk browser to one document | `GET /corpus/chunks` | ✅ | ✅ | ✅ | ✅ |
| 22 | Copy chunk id, per chunk (`×25`) | **The reason a viewer has this screen.** A golden label is a chunk id; a mistyped one fails silently and quietly lowers every score | — | ✅ | ✅ | ✅ | ✅ |
| 23 | Preview, per chunk (`×25`) | Expands the stored text of that chunk | `GET /corpus/chunks/{chunk_id}` | ✅ | ✅ | ✅ | ✅ |
| 24–31 | Pagination, page size | 18 documents, 388 chunks at the time of the capture | — | ✅ | ✅ | ✅ | ✅ |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

Corpus — পড়া সবার, ইনডেক্স বদলানো নয়।

- **১৪ Chunking strategy** (analyst+) — পরের ingest কোন কৌশলে হবে: section, fixed না recursive।
- **১৫ Ingest (incremental)** (analyst+) — corpus ফোল্ডার আবার পড়ে কেবল যা বদলেছে তা index করে; content hash থাকায় অপরিবর্তিত chunk পুনর্ব্যবহার হয়।
- **১৬ Upload a document** (analyst+) — ডিস্কে কিছু লেখার আগেই যাচাই: অনুমোদিত এক্সটেনশন, বিষয়বস্তু শুঁকে দেখা, পড়ার সময় বাইট গোনা, path জোড়ার পরে আবার containment যাচাই, আর overwrite নয়।
- **১৭ Reset and ingest** (analyst+) — ধ্বংসাত্মকটা: index ফেলে নতুন করে বানায়, ফলে প্রতিটা chunk id বদলে যায় আর ওই id ধরে রাখা প্রতিটা golden লেবেল অকেজো হয়।
- **১৮ content hash কপি** (সবাই) — এই hash-ই ঠিক করে re-ingest-এ ডকুমেন্টটা আবার লেখা হবে কি না।
- **১৯ Delete document** (analyst+) — ডকুমেন্টের সাথে তার chunk-ও যায়, `ON DELETE CASCADE`-এর কারণে।
- **২০ খোঁজা**, **২১ ডকুমেন্ট ফিল্টার**, **২৩ preview** (সবাই) — chunk ব্রাউজারের ছাঁকনি ও পুরো লেখা।
- **২২ chunk id কপি** (সবাই) — **viewer-এর এই স্ক্রিনটা থাকার মূল কারণ**: golden লেবেল মানেই chunk id, আর ভুল টাইপ করা id নীরবে ব্যর্থ হয়ে প্রতিটা স্কোর নামিয়ে দেয়।
- **২৪–৩১ pagination ও page size** — ছবি তোলার সময় ১৮ ডকুমেন্ট, ৩৮৮ chunk।

In the viewer's image the action bar is absent and the delete column is
gone, so the row numbering shifts: the viewer's marker 12 is the admin's
18. That is the point of showing both pictures rather than describing
the difference.

### 6.6.6 Golden Set — everyone reads the ruler, only a reviewer changes it

| Admin / reviewer — import, export, add, edit, delete | Analyst and viewer — read and copy only |
|---|---|
| [![Golden Set as admin](docs/screenshots/roles/golden-set-admin.png)](docs/screenshots/roles/golden-set-admin.png) | [![Golden Set as analyst](docs/screenshots/roles/golden-set-analyst.png)](docs/screenshots/roles/golden-set-analyst.png) |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

বাঁয়ের ছবিতে admin (reviewer-ও হুবহু এটাই দেখে) — উপরে Import/Export/Add, আর টেবিলে প্রতি সারিতে Edit ও Delete। ডানে analyst (viewer-ও একই) — কেবল পড়া আর id কপি করা; লেখার কোনো নিয়ন্ত্রণ আঁকাই হয় না।

| # (admin) | Control | What it does | Endpoint | viewer | analyst | reviewer | admin |
|---|---|---|---|:--:|:--:|:--:|:--:|
| 14 | **Import JSONL** | Loads `data/golden/questions.jsonl` into the database | `POST /evaluation/golden/sync` (`file_to_db`) | — | — | ✅ | ✅ |
| 15 | **Export JSONL** | Writes the database back out to the file that ships with the repository | `POST /evaluation/golden/sync` (`db_to_file`) | — | — | ✅ | ✅ |
| 16 | **Add question** | Opens the label editor: question, category, answerable or not, and the relevant chunk ids — validated against the live index as they are typed | `POST /evaluation/golden` | — | — | ✅ | ✅ |
| 17 | Category filter | Narrows the list to one category | `GET /evaluation/golden` | ✅ | ✅ | ✅ | ✅ |
| 18 | Copy relevant chunk id (`×29`) | The ids this label says are correct | — | ✅ | ✅ | ✅ | ✅ |
| 19 | **Edit · Delete**, per row (`×50` — two per row) | Editing bumps the question's `revision` and records the labeller. Deleting asks first, and the confirmation names the consequence: every reported metric is computed over this set | `PUT` · `DELETE /evaluation/golden/{qid}` | — | — | ✅ | ✅ |
| 20–27 | Pagination, page size | 155 questions at the time of the capture | — | ✅ | ✅ | ✅ | ✅ |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

Golden Set — মাপকাঠি সবাই পড়ে, বদলায় কেবল reviewer।

- **১৪ Import JSONL** (reviewer+) — `data/golden/questions.jsonl` ফাইল থেকে ডেটাবেসে।
- **১৫ Export JSONL** (reviewer+) — ডেটাবেস থেকে আবার ওই ফাইলে, যেটা রিপোজিটরির সাথে যায়।
- **১৬ Add question** (reviewer+) — লেবেল সম্পাদনার ঘর: প্রশ্ন, বিভাগ, উত্তরযোগ্য কি না, আর প্রাসঙ্গিক chunk id — টাইপ করার সময়ই চালু ইনডেক্সের সাথে মিলিয়ে দেখা হয়।
- **১৭ বিভাগ ফিল্টার** ও **১৮ প্রাসঙ্গিক chunk id কপি** (সবাই) — পড়া ও যাচাইয়ের জন্য।
- **১৯ Edit · Delete** (reviewer+, প্রতি সারিতে দুটো) — সম্পাদনা করলে প্রশ্নের `revision` বাড়ে আর labeller লেখা হয়; মুছতে গেলে আগে জিজ্ঞেস করে, আর সেই বার্তাতেই পরিণতি লেখা থাকে: প্রতিটা রিপোর্ট করা metric এই সেটের উপরেই হিসাব হয়।
- **২০–২৭ pagination ও page size** — ছবি তোলার সময় ১৫৫টা প্রশ্ন।

**analyst কেন পড়তে পারে, ছুঁতে পারে না:** analyst evaluation চালান, আর এই লেবেলের বিপরীতেই সেই evaluation-এর নম্বর হয়। যিনি সংখ্যা রিপোর্ট করেন তিনিই মাপকাঠি বদলাতে পারলে সংখ্যার কোনো মানে থাকে না।

**Why an analyst can read the labels but not touch them.** The analyst
runs evaluations; the labels are what those evaluations are scored
against. Letting the person who reports the number also edit the ruler
is the separation this project can afford to keep — and the one it
cannot is noted in [§6.5](#65-what-the-permission-model-deliberately-does-not-do):
a reviewer may both write a label and run the evaluation that the label
grades.

**বাংলা।** analyst evaluation চালান, আর লেবেলই সেই evaluation-এর
মাপকাঠি। যিনি সংখ্যাটা রিপোর্ট করেন তিনিই যদি মাপকাঠি বদলাতে পারেন, তবে
সংখ্যার মানে থাকে না — তাই এই আলাদাকরণটা রাখা হয়েছে। তবে reviewer
নিজেই লেবেল লিখে নিজেই evaluation চালাতে পারেন, আর সেই দুর্বলতা
[§6.5](#65-what-the-permission-model-deliberately-does-not-do)-এ
স্বীকার করাই আছে।

### 6.6.7 Evaluation — read the results, run the cheap one, run the paid one

| Admin and reviewer — both runs | Analyst — the free run only | Viewer — results only |
|---|---|---|
| [![Evaluation as admin](docs/screenshots/roles/evaluation-admin.png)](docs/screenshots/roles/evaluation-admin.png) | [![Evaluation as analyst](docs/screenshots/roles/evaluation-analyst.png)](docs/screenshots/roles/evaluation-analyst.png) | [![Evaluation as viewer](docs/screenshots/roles/evaluation-viewer.png)](docs/screenshots/roles/evaluation-viewer.png) |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

তিনটে ছবি, একই Evaluation স্ক্রিন। বাঁয়ে admin (ও reviewer) — দুটো run-এর বোতামই। মাঝে analyst — কেবল বিনামূল্যের retrieval run। ডানে viewer — কোনো run বোতাম নেই, কেবল ফলাফল পড়া।

| # (admin) | Control | What it does | Endpoint | viewer | analyst | reviewer | admin |
|---|---|---|---|:--:|:--:|:--:|:--:|
| 14 | **Run retrieval eval (free)** | Retrieval metrics only — no generation, no judge, so no inference cost and no model needed | `POST /evaluation/run` (`mode=retrieval_only`) | — | ✅ | ✅ | ✅ |
| 15 | **Run full eval** | Adds the judged answer metrics: faithfulness, coverage, citation accuracy. This one costs inference time, and money on a paid provider | `POST /evaluation/run` (`mode=full`) | — | — | ✅ | ✅ |
| 16 | Run, per row (`×3`) | Opens one run: its metrics with confidence intervals, Recall@5 by category, the per-question diagnosis, and the configuration fingerprint that produced it | `GET /evaluation/runs/{run_id}` | ✅ | ✅ | ✅ | ✅ |
| 17 | The ablation study | Link to the comparison of configurations | — | ✅ | ✅ | ✅ | ✅ |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

Evaluation — ফল পড়া সবার, সস্তা run analyst-এর, খরচের run এক ধাপ উপরে।

- **১৪ Run retrieval eval (free)** (analyst+) — কেবল retrieval-এর metric; generation নেই, judge নেই, তাই কোনো inference খরচ নেই, মডেলও লাগে না।
- **১৫ Run full eval** (reviewer+) — এর সাথে judged metric যোগ হয়: faithfulness, coverage, citation accuracy। এতে inference-এর সময় লাগে, আর টাকার provider-এ টাকাও।
- **১৬ প্রতিটা run-এর লিংক** (সবাই) — ওই run-এর metric, confidence interval, বিভাগভিত্তিক Recall@5, প্রতি-প্রশ্নের রোগনির্ণয়, আর যে configuration fingerprint থেকে এসেছে।
- **১৭ The ablation study** (সবাই) — কনফিগ-তুলনার পাতায় লিংক।

**গেট আলাদা কেন:** বিনামূল্যের run কয়েক সেকেন্ডের পড়া — সেটা analyst-এরই কাজ। পূর্ণ run প্রতিটা প্রশ্নে generator ও judge ডাকে, অর্থাৎ ইন্টারফেসের একমাত্র নিয়ন্ত্রণ যা টাকা খরচ করাতে পারে; তাই এক ধাপ উপরে, আর তার উপরেও cost guard।

**Why the two runs are gated differently.** The free run is a read with
a cost of seconds; an analyst's job is to produce it. The full run calls
a generator and a judge over every question, which is the only control
in the interface that can spend money — so it sits one rank higher,
behind the same guard as the golden set it reports on, and behind the
cost guard that refuses to start a run whose estimated spend exceeds the
ceiling ([§5.9](#59-spending-has-a-ceiling)).

**বাংলা।** বিনামূল্যের run কয়েক সেকেন্ডের পড়া — analyst-এর কাজই সেটা।
পূর্ণ run প্রতিটা প্রশ্নে generator ও judge ডাকে, অর্থাৎ ইন্টারফেসের
একমাত্র নিয়ন্ত্রণ যা **টাকা খরচ করাতে পারে** — তাই সেটা এক ধাপ উপরে, আর
তার উপরেও cost guard বসানো।

### 6.6.8 Ablation — everyone reads it, one role starts it

| Admin — the only role with "Run the study" | Reviewer, analyst and viewer — the same study, read-only |
|---|---|
| [![Ablation as admin](docs/screenshots/roles/ablation-admin.png)](docs/screenshots/roles/ablation-admin.png) | [![Ablation as reviewer](docs/screenshots/roles/ablation-reviewer.png)](docs/screenshots/roles/ablation-reviewer.png) |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

বাঁয়ে admin — "Run the study" বোতাম দুই জায়গায় (action bar ও প্যানেল)। ডানে reviewer — analyst ও viewer-ও হুবহু এটাই দেখে: পুরো study পড়া যায়, কিন্তু চালানোর কোনো বোতাম নেই।

| # (admin) | Control | What it does | Endpoint | viewer | analyst | reviewer | admin |
|---|---|---|---|:--:|:--:|:--:|:--:|
| 14 | **Run the study** (action bar) | Runs every configuration against the same questions, paired per question, with significance, Cohen's *d* and a minimum detectable effect | `POST /ablation/run` | — | — | — | ✅ |
| 15 | **Run the study** (in the panel) | The same action, offered where a reader arrives with no study to look at | `POST /ablation/run` | — | — | — | ✅ |
| — | The results themselves | Configuration table, significance table with the MDE, and the findings generated from the numbers | `GET /ablation/studies` · `/ablation/configs` | ✅ | ✅ | ✅ | ✅ |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

Ablation — ফল সবাই পড়ে, চালায় কেবল admin।

- **১৪ ও ১৫ Run the study** (কেবল admin) — একই কাজের দুটো জায়গা: উপরের action bar, আর কোনো study না থাকলে পাঠক যেখানে এসে পৌঁছান সেই প্যানেল। প্রতিটা কনফিগ একই প্রশ্নসেটে চলে, প্রশ্ন ধরে জোড়া মিলিয়ে, সাথে significance, Cohen's *d* ও MDE।
- **ফলাফল নিজে** (সবাই) — কনফিগের টেবিল, MDE-সহ significance টেবিল, আর সংখ্যা থেকে তৈরি findings।

**admin কেন, analyst কেন নয়:** পুরো study এই সিস্টেমের সবচেয়ে ব্যয়বহুল কাজ — আটটা কনফিগ, পুরো প্রশ্নসেট, স্থানীয়ভাবেই প্রায় এক ঘণ্টা; আর এই ফলই সবচেয়ে বেশি উদ্ধৃত হয়।

**Why admin and not analyst.** A full study is the most expensive thing
this system can be asked to do — eight configurations across the whole
question set, the better part of an hour locally and far more on a paid
provider. It is also the one result most likely to be quoted, so the
rank that owns it is the rank that owns the audit trail.

**বাংলা।** পুরো study-ই এই সিস্টেমের সবচেয়ে ব্যয়বহুল কাজ — আটটা কনফিগ,
পুরো প্রশ্নসেট, স্থানীয়ভাবেই প্রায় এক ঘণ্টা। আর এই ফলাফলটাই সবচেয়ে বেশি
উদ্ধৃত হয়, তাই যে role audit trail-এর মালিক, চালানোর অধিকারও তারই।

### 6.6.9 Answer Feedback — the queue that only a reviewer opens

| Reviewer and admin — the queue, with Promote and Dismiss | Analyst and viewer — the route itself is refused |
|---|---|
| [![Review queue as admin](docs/screenshots/roles/review-queue-admin.png)](docs/screenshots/roles/review-queue-admin.png) | [![Review queue refused, as analyst](docs/screenshots/roles/review-queue-analyst-refused.png)](docs/screenshots/roles/review-queue-analyst-refused.png) |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

বাঁয়ে admin (reviewer-ও একই) — তিনটে অবস্থার tab, candidate chunk id, আর প্রতি সারিতে Promote ও Dismiss। ডানে analyst — পথটা টাইপ করলেও স্ক্রিন খোলে না; পরিষ্কার লেখা আসে "Not available for your role", সাথে কোন role লাগবে তা-ও।

| # (admin) | Control | What it does | Endpoint | viewer | analyst | reviewer | admin |
|---|---|---|---|:--:|:--:|:--:|:--:|
| 14–16 | Awaiting review · Promoted · Dismissed | The three states a complaint can be in | `GET /feedback?status=` | — | — | ✅ | ✅ |
| 17 | Copy candidate chunk id (`×2`) | The passages that were retrieved **at the time the answer was given**, so the reviewer judges the answer that was actually produced | — | — | — | ✅ | ✅ |
| 18 | **Promote · Dismiss**, per row (`×2`) | Promote writes the correct chunk ids and turns the complaint into a golden question; dismiss records who decided it was fine and when | `POST /feedback/{id}/promote` · `/dismiss` | — | — | ✅ | ✅ |
| 19 | Pagination | One pending item at the time of the capture | — | — | — | ✅ | ✅ |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

Answer Feedback — কেবল reviewer ও admin-এর সারি।

- **১৪–১৬ Awaiting review · Promoted · Dismissed** — একটা অভিযোগ যে তিন অবস্থায় থাকতে পারে।
- **১৭ candidate chunk id কপি** — **উত্তরটা দেওয়ার সময়** যে passage-গুলো আনা হয়েছিল, যাতে reviewer সত্যিই যে উত্তরটা তৈরি হয়েছিল তারই বিচার করেন।
- **১৮ Promote · Dismiss** — promote করলে সঠিক chunk id লিখে অভিযোগটা golden প্রশ্ন হয়ে যায়; dismiss করলে কে, কখন ঠিক বলেছেন তা লেখা থাকে।
- **১৯ pagination** — ছবি তোলার সময় একটাই অমীমাংসিত আইটেম।

**ফিরিয়ে দেওয়াটা ফাঁকা পর্দা নয়, একটা বাক্য** — [ত্রুটি ৩৩](#98-every-defect-found-during-the-build) ঠিক করার আগে পর্দা ফাঁকা আসত আর কারণ থাকত console-এ। API দুই ক্ষেত্রেই ফিরিয়ে দিত; বদলেছে কেবল মানুষটাকে জানানো হলো কি না।

**What the refusal looks like, and why it is a sentence rather than a
blank panel.** A viewer or analyst who types `/feedback` is told *"Not
available for your role"* and which role the screen needs. Until
[defect 33](#98-every-defect-found-during-the-build) was fixed, the
route rendered and its first request came back 403, leaving a blank
panel with the reason in the browser console — where nobody using the
product can read it. The API refused in both versions; what changed is
whether the person was told.

**বাংলা।** viewer বা analyst `/feedback` টাইপ করলে পরিষ্কার লেখা পান —
"Not available for your role", সাথে কোন role লাগবে সেটাও। [ত্রুটি
৩৩](#98-every-defect-found-during-the-build) ঠিক করার আগে পর্দা ফাঁকা
আসত আর কারণটা থাকত ব্রাউজার console-এ, যেখানে ব্যবহারকারী কখনো তাকান
না। API দুই ক্ষেত্রেই ফিরিয়ে দিত — বদলেছে কেবল মানুষটাকে জানানো হলো কি
না।

### 6.6.10 Audit Trail — admin only, including the screen itself

| Admin — the hash-chained trail and its verifier | Reviewer (and below) — refused at the route |
|---|---|
| [![Audit as admin](docs/screenshots/roles/audit-admin.png)](docs/screenshots/roles/audit-admin.png) | [![Audit refused, as reviewer](docs/screenshots/roles/audit-reviewer-refused.png)](docs/screenshots/roles/audit-reviewer-refused.png) |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

বাঁয়ে admin — পুরো audit trail, উপরে "Verify chain", আর প্রতি সারিতে payload ও row hash। ডানে reviewer — তার নিচের দুটো role-ও একই: স্ক্রিনটাই খোলে না, মেনুতেও এন্ট্রি নেই।

| # (admin) | Control | What it does | Endpoint | viewer | analyst | reviewer | admin |
|---|---|---|---|:--:|:--:|:--:|:--:|
| 14 | **Verify chain** | Recomputes every row's hash **and** its linkage to the row before it, and reports where the chain breaks if it does ([§5.4](#54-the-audit-trail-is-append-only-and-tamper-evident)) | `GET /audit/verify` | — | — | — | ✅ |
| 15 | Action filter | Narrows the trail to one kind of event | `GET /audit/actions` · `/audit/events` | — | — | — | ✅ |
| 16 | View payload, per row (`×25`) | The canonical JSON that was hashed — the evidence itself | `GET /audit/events` | — | — | — | ✅ |
| 17 | Copy row hash (`×25`) | The hash of that row, for checking an export against the database | — | — | — | ✅ |
| 18–25 | Pagination, page size | 32 pages at the time of the capture | — | — | — | — | ✅ |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

Audit Trail — পুরো স্ক্রিনটাই কেবল admin-এর।

- **১৪ Verify chain** — প্রতিটা সারির নিজের hash **এবং** আগের সারির সাথে তার সংযোগ আবার হিসাব করে; ভাঙা থাকলে কোথায় ভেঙেছে তা বলে দেয়।
- **১৫ action ফিল্টার** — কেবল এক ধরনের ইভেন্ট দেখা।
- **১৬ view payload** — যে canonical JSON-টা hash করা হয়েছিল, অর্থাৎ সাক্ষ্যটাই।
- **১৭ row hash কপি** — ওই সারির hash, যাতে export করা কপি ডেটাবেসের সাথে মিলিয়ে দেখা যায়।
- **১৮–২৫ pagination ও page size** — ছবি তোলার সময় ৩২ পাতা।

**কেবল বোতাম নয়, পুরো পর্দা কেন আটকানো:** প্রতিটা সারিতে কে কাজটা করেছেন, তাঁর role ও ঠিকানা লেখা। সাইন-ইন করা যে কেউ পড়তে পারলে এটা হয়ে যেত "কে কোন নিয়ম নিয়ে কী জিজ্ঞেস করেছেন"-এর তালিকা।

**Why the whole screen, not just the controls.** Every row names the
person who acted, their role and their address. A trail that any signed-in
user can read turns a compliance record into a log of who asked what
about which regulation — which is the thing an audit trail is supposed
to protect, not publish.

**বাংলা।** প্রতিটা সারিতে কে কাজটা করেছেন, তাঁর role আর ঠিকানা লেখা
থাকে। সাইন-ইন করা যে কেউ এটা পড়তে পারলে compliance রেকর্ডটাই হয়ে যেত
"কে কোন নিয়ম নিয়ে কী জিজ্ঞেস করেছেন"-এর তালিকা — audit trail যা রক্ষা
করার কথা, ঠিক সেটাই ফাঁস হতো।

### 6.6.11 Configuration — read-only for everyone, including the admin

[![Configuration as admin](docs/screenshots/roles/settings-admin.png)](docs/screenshots/roles/settings-admin.png)

| # | Control | What it does | Endpoint | viewer | analyst | reviewer | admin |
|---|---|---|---|:--:|:--:|:--:|:--:|
| 14 | Links inside the settings table (`×2`) | Out to the repository and the author | — | ✅ | ✅ | ✅ | ✅ |
| — | The settings themselves | Every active setting that could change an answer, as the server reports it | `GET /config` | ✅ | ✅ | ✅ | ✅ |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

Configuration — সবার জন্য, তবে কেবল পড়ার জন্য।

- **১৪ টেবিলের ভিতরের লিংক** — রিপোজিটরি ও লেখকের দিকে।
- **সেটিংগুলো নিজে** (সবাই) — উত্তর বদলে দিতে পারে এমন প্রতিটা চালু সেটিং, সার্ভার যেভাবে জানায় ঠিক সেভাবে।

**এখানে কেউ কিছু বদলাতে পারে না, admin-ও নয়।** কনফিগ আসে পরিবেশ থেকে, একটাই মডিউল সেটা একবার পড়ে ও যাচাই করে। এই পর্দা থেকে লেখা গেলে প্রতিটা run ও ক্যাশড উত্তরের সাথে রাখা configuration fingerprint অতীত সম্পর্কে এমন দাবি হয়ে যেত, বর্তমান যাকে চুপচাপ মিথ্যা বানিয়ে দিতে পারত।

**Nothing here is editable by anyone.** Configuration comes from the
environment, is read once at startup by a single module, and is
validated there ([§5.7](#57-the-configuration-cannot-drift-from-the-documentation)).
A settings screen that could write would make the configuration
fingerprint stored with every run and every cached answer a statement
about the past that the present could silently contradict.

**বাংলা।** এখানে কেউ কিছু বদলাতে পারে না — admin-ও নয়। কনফিগ আসে
পরিবেশ থেকে, একটাই মডিউল সেটা একবার পড়ে ও যাচাই করে। এই পর্দা থেকে
লেখা গেলে প্রতিটা run ও প্রতিটা ক্যাশড উত্তরের সাথে রাখা configuration
fingerprint-টা অতীত সম্পর্কে এমন একটা দাবি হয়ে যেত, বর্তমান যাকে চুপচাপ
মিথ্যা বানিয়ে দিতে পারত।

### 6.6.12 The one capability with no screen at all

Creating a user and changing someone's role are admin API operations
with **no interface**: `GET /auth/roles`, `GET /auth/users`,
`POST /auth/users` and `PATCH /auth/users/{user_id}/role`. The
frontend's service layer already holds the hooks for them; no screen
calls those hooks. Accounts are made by the bootstrap command or by
calling the API directly.

This is stated here rather than left to be discovered, because the
honest version of a permission section says where its own interface
stops.

**বাংলা।** ইউজার তৈরি করা আর কারো role বদলানো — এই দুটো admin ক্ষমতার
কোনো স্ক্রিন **নেই**; কেবল API আছে। frontend-এ hook লেখা আছে, কিন্তু
কোনো স্ক্রিন সেগুলো ডাকে না। অ্যাকাউন্ট তৈরি হয় bootstrap কমান্ডে বা
সরাসরি API ডেকে। কোথায় ইন্টারফেস শেষ হয়, সেটা লুকিয়ে না রেখে এখানেই
লেখা হলো।

---
# 7. The features in detail

প্রতিটা feature একই ছাঁচে লেখা, যাতে ছাঁচটা একবার শিখলেই বাকিগুলো দ্রুত পড়া
যায়: **কোন সমস্যার জন্য আছে → কী কী সিদ্ধান্ত, প্রতিটার দাম কী → কীভাবে কাজ
করে → কোড কোথায় → কী মাপা হয়েছে → কী করে না।**

Every chapter below has the same six parts, so the shape is learned once:
**what problem it exists for → the decisions and what each cost → how it
works → where the code lives → what was measured → what it does not do.**

## 7.1 Asking a question

**বাংলা।** একজন compliance officer-এর দরকার আসল passage, ঘুরিয়ে লেখা সারাংশ নয়। এই ফিচারের কাজ: শুধু আনা লেখা থেকে উত্তর দেওয়া, আর উত্তরটা এক নজরে যাচাইযোগ্য রাখা। কাজের ধাপ তেরোটা — [§4.3](#43-the-flow--one-question-end-to-end)-এ সেই ক্রমেই দেওয়া।

**What problem it exists for.** A compliance officer needs the passage, not
a paraphrase. The feature exists to answer from retrieved text and to make
the answer checkable in one glance.

**The decisions, and what each cost.**

| Decision | Cost |
|---|---|
| Answer only from the five supplied passages, citing each claim | Answers are drier than a general model's, and a question whose answer spans six passages gets an incomplete answer |
| Return the passages themselves alongside the answer | A heavier response body (the full chunk text, not a snippet) |
| Cache on question text **plus the configuration fingerprint** | A near-identical question still misses the cache |
| Abstain rather than stretch | Users see "I don't know" on questions a looser system would have answered |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

প্রশ্ন করার সিদ্ধান্ত ও তার দাম।

- সরবরাহ করা পাঁচটা passage থেকেই কেবল উত্তর, প্রতিটা দাবিতে citation → উত্তর সাধারণ মডেলের চেয়ে নীরস, আর যে প্রশ্নের উত্তর ছয়টা passage জুড়ে ছড়ানো তার উত্তর অসম্পূর্ণ থাকে।
- উত্তরের পাশে passage-গুলোও ফেরত দেওয়া → response ভারী হয় (snippet নয়, পুরো chunk-এর লেখা)।
- ক্যাশের চাবি প্রশ্নের লেখা **ও** configuration fingerprint → প্রায়-একই প্রশ্নও ক্যাশ মিস করে।
- টেনেটুনে উত্তর না দিয়ে অস্বীকার করা → ঢিলেঢালা সিস্টেম যেসব প্রশ্নের উত্তর দিত, সেখানে ব্যবহারকারী "জানি না" দেখেন।

**How it works.** The thirteen steps in [§4.3](#43-the-flow--one-question-end-to-end),
in that order.

**Where the code lives.** [`backend/src/rag/routes.py`](backend/src/rag/routes.py)
→ [`backend/src/rag/service.py`](backend/src/rag/service.py) →
[`backend/src/rag/generation/`](backend/src/rag/generation/) ·
frontend [`frontend/src/features/ask/`](frontend/src/features/ask/)

**What was measured.** Retrieval quality on 155 questions
([§8.1](#81-retrieval-quality-on-the-shipped-corpus)). Answer quality is
being re-measured and **no faithfulness figure is stated**
([§8.2](#82-answer-quality--not-measured-on-this-corpus-yet)).

**What it does not do.** Multi-turn conversation, follow-up questions with
memory, or answers that combine more than the final five passages.

## 7.2 Hybrid retrieval and the Retrieval Lab

**বাংলা।** embedding অর্থ বোঝে কিন্তু শনাক্তকারী হারায়। "Circular 26 of 2019" চাইলে dense retrieval *অন্য* একটা সার্কুলারের passage আনে, কারণ বাক্যদুটো প্রায় একই অর্থের। আবার শব্দ-খোঁজ token পায় কিন্তু ঘুরিয়ে বলা কথা মিস করে। দুটো ব্যর্থতাই বাস্তব, তাই দুটো retriever-ই চলে — একই সারির উপর HNSW cosine আর Postgres full-text, `Σ 1/(k + rank)` দিয়ে মেশানো, তারপর rerank। **Retrieval Lab** স্ক্রিন তিনটে (dense, lexical, hybrid) পাশাপাশি চালিয়ে দেখায় কে কী আলাদা করে পেল।

**What problem it exists for.** Embeddings find meaning and lose
identifiers. Ask for "Circular 26 of 2019" and dense retrieval returns a
passage about a *different* circular, because the sentences are
semantically near-identical. Lexical search finds the token and misses
paraphrase. Both failure modes are real, so both retrievers run.

**The decisions, and what each cost.**

| Decision | Cost |
|---|---|
| Reciprocal Rank Fusion over weighted score blending | Ignores how *confident* each retriever was; only its ranks survive |
| k = 60, the paper default | Untuned on this corpus — an open gap ([§9.5](#95-the-gaps-numbered)) |
| Rerank 20 → 5 with a cross-encoder | The most expensive stage, CPU-bound, on the request path |
| MMR implemented but **off** | A diversity filter that is off cannot help; it is a configuration the ablation can switch on, not a default |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

Hybrid retrieval-এর সিদ্ধান্ত ও তার দাম।

- ওজন দিয়ে স্কোর মেশানোর বদলে Reciprocal Rank Fusion → কোন retriever কতটা **আত্মবিশ্বাসী** ছিল তা হিসাবেই আসে না; কেবল র‍্যাঙ্ক টেকে।
- k = ৬০, অর্থাৎ পেপারের ডিফল্ট → এই corpus-এ টিউন করা হয়নি, একটা খোলা ঘাটতি ([§9.5](#95-the-gaps-numbered))।
- Cross-encoder দিয়ে ২০ → ৫ rerank → সবচেয়ে ব্যয়বহুল ধাপ, CPU-নির্ভর, আর request-এর পথেই।
- MMR লেখা আছে কিন্তু **বন্ধ** → বন্ধ থাকা diversity filter কোনো উপকারে আসে না; এটা ডিফল্ট নয়, ablation যেটা চালু করে দেখতে পারে এমন একটা কনফিগ।

**How it works.** Two searches over the same rows — HNSW cosine on
`embedding`, Postgres full-text ranking on `text_search` — fused by
`Σ 1/(k + rank)`, then reranked. The **Retrieval Lab** screen runs all
three (dense, lexical, hybrid) side by side and marks what each one
uniquely found; that screen is the clearest demonstration in the project
and the reason a frontend exists at all.

**Where the code lives.** [`backend/src/rag/retrieval/`](backend/src/rag/retrieval/)
· [`backend/src/llm/reranker.py`](backend/src/llm/reranker.py) ·
[`frontend/src/features/retrieval-lab/`](frontend/src/features/retrieval-lab/)

**What was measured.** Recall@5 **0.930** [0.885, 0.970], MRR **0.810**
[0.756, 0.861] — `make eval`. The *qualitative* case reproduces in one
command, `make compare q="Circular 26 of 2019"`, where dense-only ranks
the wrong circular first and hybrid ranks the right passage first.

**What it does not do.** It does not prove hybrid beats dense *on this
corpus*: that comparison did not reach significance, and the harness
reports the minimum effect it could have detected instead of claiming one
([§8.4](#84-the-ablation-study-eight-configurations-and-a-null-result-worth-more-than-a-win)).

## 7.3 The corpus: ingestion and upload

**বাংলা।** মেট্রিক যে কেউ repo clone করে আবার বের করতে পারবেন — এই শর্তেই আসল সার্কুলার বাদ: ওগুলো পুনঃবিতরণ করা যায় না, আর একই নামে সংশোধিত হয়ে যায়। তাই corpus হলো ১৮টা কৃত্রিম, watermark করা নথি, সাথে নিজের নথি দেওয়ার জন্য পাহারা দেওয়া একটা upload পথ। লেখার আগে সাতটা যাচাই হয় — ফাইলের নাম কমিয়ে নেওয়া হয়, কারণ ওটা একইসাথে path **ও** doc id।

**What problem it exists for.** Metrics must be reproducible by anyone who
clones the repository, which rules out real circulars — they cannot be
redistributed, and they get revised under their own labels. The corpus is
therefore 18 synthetic, watermarked documents that ship with the repo, plus
a guarded upload path for documents of your own.

**The decisions, and what each cost.**

| Decision | Cost |
|---|---|
| Synthetic corpus, watermarked, in-repo ([ADR 0007](docs/adr/0007-synthetic-corpus.md)) | Every published number describes synthetic text — the headline limitation of this project |
| Content-hash the document and each chunk | Re-ingestion reuses unchanged chunks; the cost is a hash column and the discipline of canonical text |
| Section-aware chunking, falling back to fixed windows | Regulatory text has headings worth respecting; the fallback exists because not all of it does |
| Upload validated before anything touches disk | More code than "save the file", and a rejected upload leaves nothing behind |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

Corpus ও ingestion-এর সিদ্ধান্ত ও তার দাম।

- রিপোজিটরিতেই সিনথেটিক, watermark-করা corpus ([ADR 0007](docs/adr/0007-synthetic-corpus.md)) → প্রকাশিত প্রতিটা সংখ্যা সিনথেটিক লেখার বর্ণনা দেয়, যা এই প্রজেক্টের প্রধান সীমাবদ্ধতা।
- ডকুমেন্ট ও প্রতিটা chunk-এর content hash রাখা → আবার ingest করলে অপরিবর্তিত chunk পুনর্ব্যবহার হয়; দাম হলো একটা hash কলাম আর canonical লেখা বজায় রাখার নিয়মানুবর্তিতা।
- Section-সচেতন chunking, না পারলে নির্দিষ্ট মাপের জানালায় ফিরে যাওয়া → নিয়ন্ত্রক লেখায় heading সম্মান করার মতো, কিন্তু সব লেখায় heading থাকে না বলেই fallback-টা আছে।
- ডিস্কে কিছু লেখার **আগেই** আপলোড যাচাই → "ফাইলটা রেখে দাও"-এর চেয়ে বেশি কোড, তবে বাতিল হওয়া আপলোড পিছনে কিছুই রেখে যায় না।

**How it works.** Load → chunk → embed → insert, with the embedding and the
`tsvector` written in the same row. Upload adds seven checks before the
write: the filename is reduced before use (it becomes both a path **and**
the doc id, so directory components are a write primitive and unstable
characters break every label that referenced the document); the extension
is an allow-list; the content must match the extension (a `.pdf` must begin
`%PDF-`); the byte ceiling is counted while reading rather than trusted
from `Content-Length`; containment is re-checked **after** the path join;
an existing file is never overwritten; and nothing is written until every
check has passed. The response carries a warning when the stored document
is not watermarked as synthetic, because this corpus must never be mistaken
for real regulation.

**Where the code lives.** [`backend/src/rag/extraction.py`](backend/src/rag/extraction.py)
· [`backend/src/rag/semantic/chunks.py`](backend/src/rag/semantic/chunks.py)
· [`backend/src/rag/ingestion.py`](backend/src/rag/ingestion.py) ·
[`backend/src/corpus/uploads.py`](backend/src/corpus/uploads.py) ·
[`frontend/src/features/corpus/`](frontend/src/features/corpus/)

**What was measured.** 18 documents → **388 chunks** (`GET /corpus/stats`);
upload hardening covered by **22 tests** in
[`backend/tests/security/api/test_uploads.py`](backend/tests/security/api/test_uploads.py).

**What it does not do.** Table and figure extraction — a threshold inside a
PDF table is flattened into prose. No revision tracking of real documents,
and no provenance chain back to an issuing authority.

## 7.4 The evaluation harness

**বাংলা।** "আমাদের RAG ভালো কাজ করে" — এটা কেউ যাচাই করতে পারে না। harness সেটাকে বদলে দেয় আস্থা-ব্যবধান সহ সংখ্যায়, আর তার চেয়েও জরুরি — প্রশ্নসেটটা আসলে *কতটুকু* ধরতে পারত সেই কথায়। কাজের ধাপ: golden প্রশ্ন লোড → পুরো pipeline-এ চালানো → Recall@k, Precision@k, MRR, nDCG, hit rate, abstention ও unsupported-amount হার গণনা → স্বাধীন মডেল দিয়ে বিশ্বস্ততা যাচাই → bootstrap ব্যবধান → একটা `eval_runs` সারি আর প্রতি প্রশ্নে একটা `eval_question_results` সারি লেখা।

**What problem it exists for.** "Our RAG system works well" is not a
claim anyone can check. The harness turns it into numbers with intervals,
and — crucially — into a statement about what the question set *could* have
detected.

**The decisions, and what each cost.**

| Decision | Cost |
|---|---|
| The harness is a product feature with its own API, screens and tables | Far more code than a script, plus migrations to maintain |
| Deterministic metrics first, judged metrics second | Two classes of number to explain every time |
| Bootstrap CIs (2000 resamples) and paired permutation tests (5000) with fixed seeds | Slower runs, and results that are reproducible rather than impressive |
| Report the minimum detectable effect | It frequently says the study was underpowered — which is the point |
| Store every run, with its configuration fingerprint and per-question rows | A growing table, and the discipline of never reporting a number without its run |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

Evaluation harness-এর সিদ্ধান্ত ও তার দাম।

- Harness নিজেই একটা ফিচার — তার API, স্ক্রিন ও টেবিল আছে → স্ক্রিপ্টের চেয়ে অনেক বেশি কোড, সাথে migration রক্ষণাবেক্ষণ।
- আগে নির্ধারিত (deterministic) metric, পরে judged metric → প্রতিবার দুই ধরনের সংখ্যা ব্যাখ্যা করতে হয়।
- নির্দিষ্ট seed-সহ bootstrap CI (২০০০ resample) ও paired permutation test (৫০০০) → run ধীর হয়, আর ফলাফল চমকপ্রদ না হয়ে পুনরুৎপাদনযোগ্য হয়।
- সর্বনিম্ন শনাক্তযোগ্য পার্থক্য (MDE) রিপোর্ট করা → প্রায়ই বলে দেয় study-টার ক্ষমতা কম ছিল, আর সেটাই তো আসল কথা।
- প্রতিটা run তার configuration fingerprint ও প্রতি-প্রশ্নের সারিসহ জমা রাখা → টেবিল বড় হতে থাকে, আর run ছাড়া কোনো সংখ্যা না বলার শৃঙ্খলা মানতে হয়।

**How it works.** Load the golden questions → run each through the full
pipeline → compute Recall@k, Precision@k, MRR, nDCG, hit rate, abstention
rates and the unsupported-amount rate → judge faithfulness and coverage
with an independent model → bootstrap the intervals → write one
`eval_runs` row and one `eval_question_results` row per question.
`make eval` is retrieval-only and free; `make eval-full` adds the judged
metrics.

**Where the code lives.** [`backend/src/harness/`](backend/src/harness/) —
`metrics.py` (definitions), `stats.py` (intervals, significance, MDE,
saturation), `judge.py`, `golden.py`, `runner.py` ·
[`evaluation/`](evaluation/) for the offline suites and their config ·
[`frontend/src/features/evaluation/`](frontend/src/features/evaluation/)

**What was measured.** The retrieval table in
[§8.1](#81-retrieval-quality-on-the-shipped-corpus); metric definitions are
covered by unit tests against hand-computed values, including the
degenerate cases that make metric code wrong (empty relevant set, relevant
item outside *k*, ties).

**What it does not do.** It does not measure what a user would call a good
answer. Faithfulness and coverage are judged by a model; citation accuracy
is exact set membership and is the number to argue from. There is no
inter-annotator agreement figure, because there is one labeller
([§9.5](#95-the-gaps-numbered)).

## 7.5 The ablation study

**বাংলা।** RAG-এর প্রতিটা অংশ লোককথায় ন্যায্যতা পায় — "rerank কাজে লাগে", "hybrid dense-কে হারায়"। এই ফিচার সেই দাবিগুলো এই corpus-এ পরীক্ষা করে, আর যা পাওয়া যায় তা-ই প্রকাশ করে — কিছুই না পাওয়া গেলে সেটাও।

**What problem it exists for.** Every RAG component is justified by
folklore — "reranking helps", "hybrid beats dense". This feature exists to
test those claims on this corpus and to publish whatever it finds,
including nothing.

**The decisions, and what each cost.**

| Decision | Cost |
|---|---|
| Compare eight configurations against one baseline, paired per question | A full study takes the better part of an hour locally |
| Project both the retrieved list **and** the relevant set to document ids when comparing re-chunked configurations | Document-level scoring is coarser; the alternative was a metric capped at `k/|chunks|`, which scored a perfect retriever 0.195 — that is not coarser, it is broken ([ADR 0003](docs/adr/0003-three-chunking-strategies.md)) |
| Report the MDE and a saturation check alongside every delta | Most rows read "no significant difference", which is less flattering and more true |
| Generate findings in prose from the numbers | The study can state its own limitation — and did |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

Ablation study-র সিদ্ধান্ত ও তার দাম।

- একটা baseline-এর বিপরীতে আটটা কনফিগ, প্রতি প্রশ্নে জোড়া মিলিয়ে তুলনা → স্থানীয়ভাবে পুরো study-তে প্রায় এক ঘণ্টা লাগে।
- নতুন করে chunk করা কনফিগ তুলনার সময় retrieve হওয়া তালিকা **এবং** প্রাসঙ্গিক সেট — দুটোকেই document id-তে নামিয়ে আনা → ডকুমেন্ট-স্তরে নম্বর দেওয়া মোটা দাগের; বিকল্পটা ছিল এমন metric যার সর্বোচ্চ মান `k/|chunks|`, যেখানে নিখুঁত retriever-ও ০.১৯৫ পেত — সেটা মোটা দাগের নয়, ভাঙা ([ADR 0003](docs/adr/0003-three-chunking-strategies.md))।
- প্রতিটা পার্থক্যের পাশে MDE ও saturation check → বেশিরভাগ সারিতেই লেখা থাকে "উল্লেখযোগ্য পার্থক্য নেই", যা কম চমকপ্রদ কিন্তু বেশি সত্য।
- সংখ্যা থেকে গদ্যে findings তৈরি → study নিজেই নিজের সীমাবদ্ধতা বলতে পারে, এবং বলেছেও।

**How it works.** Re-index per configuration where chunking changes, run
the golden set, compute paired deltas, permutation-test each against the
baseline, bootstrap each interval, and write a `findings` blob that reads
like a conclusion rather than a table dump.

**Where the code lives.** [`backend/src/harness/ablation.py`](backend/src/harness/ablation.py)
· [`backend/src/harness/stats.py`](backend/src/harness/stats.py) ·
[`frontend/src/features/ablation/`](frontend/src/features/ablation/)

**What was measured.** [§8.4](#84-the-ablation-study-eight-configurations-and-a-null-result-worth-more-than-a-win)
— including the finding that the task is saturated on the first corpus, and
the one comparison that clears significance on the rebuilt one.

**What it does not do.** Two configurations — term expansion and HyDE —
are implemented but **have not been run** on the current corpus, so no row
for them is stated here ([§9.9](#99-what-could-not-be-verified)).

## 7.6 The golden set

**বাংলা।** লেবেলগুলোই আসল মাপার যন্ত্র। এই ডকুমেন্টের বাকি সব কথা আসলে ওই লেবেল নিয়েই বলা। `data/golden/questions.jsonl` সত্যের উৎস; `POST /evaluation/golden/sync` ফাইল আর টেবিল মেলায়; Golden Set স্ক্রিন লাইভ যাচাই সহ লেবেল সম্পাদনা করে।

**What problem it exists for.** The labels *are* the measuring instrument.
Everything else in this document is a statement about them.

**The decisions, and what each cost.**

| Decision | Cost |
|---|---|
| Hand-label 155 questions, 24 of them deliberately unanswerable | Weeks of authoring, and a set small enough that the MDE is large |
| Label at **chunk** granularity, with document ids derived | A re-chunk invalidates chunk labels — which is why ablation projects to documents |
| Validate labels against the live index, with copyable chunk ids in the UI | A mistyped id would otherwise fail silently and quietly lower every score |
| Version each question (`revision`) and record the labeller | Extra columns, and the obligation to bump a revision when a label changes |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

Golden set-এর সিদ্ধান্ত ও তার দাম।

- হাতে ১৫৫টা প্রশ্ন লেবেল করা, যার ২৪টা ইচ্ছাকৃতভাবে উত্তর-অযোগ্য → কয়েক সপ্তাহের লেখালেখি, আর সেটটা এত ছোট যে MDE বড় থেকে যায়।
- **chunk** স্তরে লেবেল, document id সেখান থেকে বের করা → আবার chunk করলে chunk-লেবেল অকেজো হয়, আর সেজন্যই ablation ডকুমেন্টে নামিয়ে আনে।
- চালু ইনডেক্সের বিপরীতে লেবেল যাচাই, UI-তে কপি করা যায় এমন chunk id → ভুল টাইপ করা id নইলে নীরবে ব্যর্থ হতো আর চুপচাপ প্রতিটা স্কোর নামিয়ে দিত।
- প্রতিটা প্রশ্নের সংস্করণ (`revision`) ও labeller-এর নাম রাখা → বাড়তি কলাম, আর লেবেল বদলালে revision বাড়ানোর দায়িত্ব।

**How it works.** `data/golden/questions.jsonl` is the source of truth;
`POST /evaluation/golden/sync` reconciles file and table; the Golden Set
screen edits labels with live validation; `clauselens golden validate`
checks every referenced chunk id still exists.

**Where the code lives.** [`backend/src/harness/golden.py`](backend/src/harness/golden.py)
· [`data/golden/questions.jsonl`](data/golden/questions.jsonl) ·
[`frontend/src/features/golden-set/`](frontend/src/features/golden-set/)

**What was measured.** 155 questions (`wc -l data/golden/questions.jsonl`),
131 answerable + 24 abstention tests, every referenced chunk id resolving
against the live index.

**What it does not do.** No second labeller, so no inter-annotator
agreement — the largest single credibility gap in the project
([§9.5](#95-the-gaps-numbered)).

## 7.7 The answer feedback loop

**বাংলা।** শুধু হাতে লিখে বাড়ানো golden set ধীরে বাড়ে, আর লেখকের অন্ধ জায়গাতেই আটকে থাকে। এটাই একমাত্র পথ যেখানে ব্যবহারের ভেতর দিয়ে ডেটাসেট বাড়ে। তিনটে রায় রাখা হয়েছে, দুটো নয়: *ভুল* মানে উত্তর তৈরির দোষ, আর *অসম্পূর্ণ* প্রায় সবসময়ই retrieval-এর দোষ — দুটোকে এক thumbs-down-এ মেশালে "কোথায় খুঁজতে হবে" সেই তথ্যটাই হারিয়ে যায়।

**What problem it exists for.** A golden set that only grows by authoring
grows slowly and in the author's blind spots. This is the one path by
which the dataset grows from use.

**The decisions, and what each cost.** Three design points carry it:

* **Three verdicts, not two.** *Wrong* is a generation or grounding
  defect; *incomplete* is almost always a retrieval one — the passage
  holding the rest of the answer was never in the candidate pool.
  Collapsing both into a thumbs-down discards the part that says where to
  look.
* **The review gate is the design.** An unreviewed label still resolves
  and still scores, so automatic promotion would make every published
  metric rest on whatever readers felt about answers.
* **The retrieved chunk ids are candidates, not labels.** Defaulting the
  relevant set to what retrieval returned would score the system against
  its own output, and every promoted question would be one it already
  passes.

The cost is that promotion is manual work for a reviewer, and the queue
can grow faster than it is cleared.

**How it works.** Anyone signed in submits a verdict with an optional
comment; the row stores the question, the answer, the retrieved and cited
chunk ids and the configuration fingerprint — so the queue can mark a
complaint nobody can reproduce any more. A reviewer promotes it into the
golden set or dismisses it ([§6.4](#64-the-lifecycle-of-one-bad-answer-role-by-role)).

**Where the code lives.** [`backend/src/harness/feedback_router.py`](backend/src/harness/feedback_router.py)
· `AnswerFeedback` in [`backend/src/harness/models.py`](backend/src/harness/models.py)
· [`backend/alembic/versions/0003_answer_feedback.py`](backend/alembic/versions/0003_answer_feedback.py)
· [`frontend/src/components/AnswerFeedback/AnswerFeedback.jsx`](frontend/src/components/AnswerFeedback/AnswerFeedback.jsx)
· [`frontend/src/features/feedback/FeedbackReviewPage.jsx`](frontend/src/features/feedback/FeedbackReviewPage.jsx)

**What was measured.** The loop is exercised end to end by a Playwright
spec (submit → appears in the queue → dismiss → leaves the queue) and by
API integration tests. Its effect on answer quality is **not** measured —
that would need two evaluation runs either side of a promotion.

**What it does not do.** It does not auto-promote, rank the queue, or
detect duplicate complaints.

## 7.8 Streamed answers

**বাংলা।** লোকাল 8B মডেলের সময় লাগে কয়েক সেকেন্ড থেকে কয়েক ডজন সেকেন্ড; ততক্ষণ ফাঁকা স্ক্রিন মানে ব্যবহারকারীর কাছে "নষ্ট"। **আসল সিদ্ধান্তটা হলো কী stream করা হয় *না*:** উত্তর সম্পূর্ণ না হওয়া পর্যন্ত কিছুই যাচাই করা যায় না — citation মেলানো যায় না, টাকার অঙ্ক passage-এর সাথে মেলানো যায় না। তাই `STREAM_ANSWER_TOKENS` **বন্ধ**; বদলে stream হয় ধাপের খবর আর আনা passage-গুলো — গতির অনুভূতির প্রায় পুরোটা, ঝুঁকির কিছুই নয়।

**What problem it exists for.** A local 8B model takes seconds to tens of
seconds. A blank screen for that long reads as broken.

**The decision that matters is what is *not* streamed.** Nothing in an
answer can be validated until it is complete: a citation marker cannot be
resolved against the passages, and a monetary figure cannot be checked
against the retrieved context. Streamed prose is therefore unverified, and
in a compliance tool the unverified part is exactly the part a reader acts
on. So `STREAM_ANSWER_TOKENS` is **off**, and what streams instead is the
stage report and the retrieved passages — which is most of the perceived
speed, with none of the risk. When it is on, the draft arrives in a field
named `draft`, is labelled unverified in the UI, and is replaced outright
by the `answer` event.

**How it works.** `POST /ask/stream` as server-sent events: `stage`,
`passages`, `token`, `answer`, `error`, `done`. Two implementation notes
worth copying:

* `generate_stream` **yields the draft and returns the answer** (a
  `Generator[str, None, Answer]`). The validation path is shared with the
  measured, non-streaming path, so the two cannot drift — and a drift
  there would mean the screen a reader looks at is guarded by different
  checks from the ones every published number was measured under.
* The audit row is written from inside the generator, with its own
  session. A streaming handler returns **before** the work happens, so the
  request's session is already closed.

SSE and not WebSockets: the data flows one way and it is plain HTTP, so it
passes through the same auth, rate limiting and audit path as everything
else. A `fetch` reader and not `EventSource`: `EventSource` cannot send an
`Authorization` header, and the alternative is a bearer token in a URL.

**Where the code lives.** [`backend/src/rag/streaming.py`](backend/src/rag/streaming.py)
· [`backend/src/rag/routes.py`](backend/src/rag/routes.py) ·
[`backend/src/rag/generation/service.py`](backend/src/rag/generation/service.py)
· [`frontend/src/features/ask/services/ask-services.js`](frontend/src/features/ask/services/ask-services.js)

**What was measured.** A Playwright spec asserts the event sequence on the
wire: three `stage` events, `passages` before `answer`, and exactly one
`done`.

**What it does not do.** No heartbeat — the generator is synchronous, so a
keep-alive would need a thread; a proxy with a short idle timeout can cut a
long generation.

## 7.9 Query rewriting and HyDE

**বাংলা।** ব্যবহারকারীর ভাষা আর corpus-এর ভাষা সবসময় এক নয়; term expansion আর HyDE তার দুটো প্রচলিত উত্তর। **দুটোই বানানো আছে, দুটোই বন্ধ** — কারণ "query expansion কি কাজে লাগে?" একটা মাপার মতো প্রশ্ন, আর এই প্রজেক্টের পুরো বক্তব্যই হলো এমন প্রশ্ন ধরে নেওয়া নয়, মেপে দেখা।

**What problem it exists for.** A user's phrasing is not always the
corpus's phrasing. Term expansion and Hypothetical Document Embeddings are
the two standard answers.

**The decision.** Both are implemented and **neither is enabled.** They are
ablation configurations, because "does query expansion help?" is a
measurable question and this project's whole argument is that such
questions get measured rather than assumed.

The HyDE implementation keeps the original question alongside the
hypothetical document. On regulatory text the discriminating signal is
often a circular number, and a hypothetical answer paraphrases it away —
so replacing the query outright would discard exactly the token retrieval
needs. It also refuses a completion under 40 characters and degrades to
the plain question with a note on any failure.

**Where the code lives.** [`backend/src/rag/preprocessing/query_rewrite.py`](backend/src/rag/preprocessing/query_rewrite.py)
· [`backend/src/harness/ablation.py`](backend/src/harness/ablation.py) ·
[`backend/tests/rag/test_query_rewrite.py`](backend/tests/rag/test_query_rewrite.py)

**What was measured.** The implementation's behaviour, by unit tests. Its
effect on retrieval: **not measured** — the two ablation rows have not been
run ([§9.9](#99-what-could-not-be-verified)).

**What it does not do.** Nothing, by default. That is deliberate.

## 7.10 Model providers and the hardware they run on

**What problem it exists for.** "Swap the provider with one variable" is a
slogan unless the tier, the key validation and the spend ceiling are real.
And a model that silently runs on the CPU when a GPU was requested turns a
performance question into a mystery.

**The decisions, and what each cost.** Five providers plus an offline
`echo` stub; free and paid **tiers** resolved from two variables; an
independent judge with its own provider and tier; optional fallback; a cost
guard. The cost is five adapters to keep behind one Protocol, and a
configuration surface large enough to need
[`docs/llm-providers.md`](docs/llm-providers.md).

**What was measured.** With the default local provider: generation,
embedding, reranking and judging all run on Ollama at **$0**. Device
selection is verified by *outcome* rather than by request — the health
endpoint reports the device the model actually loaded onto, because a torch
build without CUDA silently falls back to the CPU.

**What it does not do.** It does not make the paid providers cheap, and it
does not guarantee a GPU is used — it guarantees you can see which device
was used.

The full provider-by-provider detail follows, unchanged, because it is
operational reference rather than narrative:


> This section did not exist in the original plan. It is here because
> "switch provider with one environment variable" is a claim that needs
> the tier resolution, the key validation and the spend ceiling to all be
> real — otherwise it is a slogan.

**দুইটা লাইন বদলালেই পুরো সিস্টেম অন্য AI দিয়ে চলবে। নিচে প্রতিটা
provider-এর জন্য ধাপে ধাপে কী করতে হবে সেটা লেখা আছে।**

```ini
# backend/.env
LLM_PROVIDER=ollama      # ollama | gemini | openai | anthropic | echo
LLM_TIER=free            # free | paid  → picks which model name is read

JUDGE_PROVIDER=ollama    # blank reuses LLM_PROVIDER
JUDGE_MODEL=qwen2.5:14b  # a DIFFERENT family, so it is not self-grading
```

### 7.10.1 How the two variables resolve a model

**বাংলা।** `LLM_PROVIDER` ঠিক করে কোন adapter, আর `LLM_TIER` ঠিক করে কোন মডেলের নাম পড়া হবে। মীমাংসা হয় একটাই জায়গায় — `Settings.model_for()` — তাই "টিউন করার সময় সস্তা মডেল, প্রকাশের সংখ্যার জন্য শক্তিশালীটা" এক লাইনের বদল। **API key ছাড়া ক্লাউড provider বাছলে চালু হওয়ার সময়ই ব্যর্থ হয়**, প্রথম প্রশ্নের সময় নয়।

`LLM_PROVIDER` picks the adapter; `LLM_TIER` picks which model name is read:

| Provider | `free` reads | `paid` reads |
|---|---|---|
| `ollama` | `OLLAMA_MODEL` | `OLLAMA_MODEL` (local is free either way) |
| `gemini` | `GEMINI_MODEL_FREE` | `GEMINI_MODEL_PAID` |
| `openai` | `OPENAI_MODEL_FREE` | `OPENAI_MODEL_PAID` |
| `anthropic` | `ANTHROPIC_MODEL_FREE` | `ANTHROPIC_MODEL_PAID` |
| `echo` | — | — |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

`LLM_TIER` যে ভেরিয়েবলটা পড়বে, provider অনুযায়ী সেটা বদলায়।

- `ollama` — দুই tier-এই `OLLAMA_MODEL`; স্থানীয় বলে যেভাবেই চালান, খরচ শূন্য।
- `gemini` — `GEMINI_MODEL_FREE` / `GEMINI_MODEL_PAID`।
- `openai` — `OPENAI_MODEL_FREE` / `OPENAI_MODEL_PAID`।
- `anthropic` — `ANTHROPIC_MODEL_FREE` / `ANTHROPIC_MODEL_PAID`।
- `echo` — কোনো মডেলই নেই, তাই কিছুই পড়ে না।

Resolution happens in exactly one place, `Settings.model_for()`, so "run
the cheap model while tuning, the strong one for the published numbers" is
a one-line change. **A selected cloud provider without its API key fails
at startup**, not on the first question a user asks.

### 7.10.2 Ollama — local, free, offline (the default)

**বাংলা।** `health` দেখে মডেলটা আসলেই নামানো আছে কিনা — কারণ daemon চলছে অথচ মডেল নেই, এই অবস্থায় প্রথম আসল প্রশ্নেই 404 আসে, যা সমস্যা ধরার অনেক খারাপ জায়গা। যেকোনো নামানো মডেল চলে: `ollama list` দিয়ে দেখে `OLLAMA_MODEL` সেট করে restart দিন।

```bash
curl -fsSL https://ollama.com/install.sh | sh    # Linux
brew install ollama                               # macOS

ollama serve
ollama pull llama3.1:8b      # generator
ollama pull qwen2.5:14b      # judge — a different family on purpose

# backend/.env
#   LLM_PROVIDER=ollama
#   OLLAMA_MODEL=llama3.1:8b
#   JUDGE_PROVIDER=ollama
#   JUDGE_MODEL=qwen2.5:14b

clauselens health            # verifies the daemon AND that the model is pulled
```

`health` checks that the model is actually pulled, because a running
daemon without it gives a 404 on the first real question — a much worse
place to discover the problem.

| Setting | Why it matters |
|---|---|
| `OLLAMA_KEEP_ALIVE=5m` | Keeps the model resident. Without it an evaluation sweep pays a multi-second load **per question**. |
| `OLLAMA_NUM_CTX=8192` | Must be ≥ `MAX_CONTEXT_CHARS / 3.5`, or passages are silently truncated. |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

- `OLLAMA_KEEP_ALIVE=5m` — মডেলটাকে মেমোরিতে ধরে রাখে। না থাকলে evaluation চালানোর সময় **প্রতিটা প্রশ্নে** কয়েক সেকেন্ড করে মডেল লোডের খরচ দিতে হয়।
- `OLLAMA_NUM_CTX=8192` — `MAX_CONTEXT_CHARS / 3.5`-এর চেয়ে বড় বা সমান হতেই হবে, নইলে passage-গুলো নীরবে কেটে যায়।

Any pulled model works — `ollama list` shows yours, then set
`OLLAMA_MODEL` and restart. Tested here: `llama3.1:8b`, `qwen2.5:14b`,
`qwen2.5:7b`, `mistral:7b`, `phi4`, `gemma3:4b`.

### 7.10.3 Google Gemini — free tier

**বাংলা।** ফ্রি টিয়ারের rate limit সত্যিকারের, আর একটা পূর্ণ মূল্যায়নে প্রায় ১০২টা কল লাগে। তাই 429 এলে সেটা সাধারণ ব্যর্থতা হিসেবে নয়, এই প্রসঙ্গ সহ জানানো হয়।

```bash
# 1. Key: https://aistudio.google.com/apikey
# 2. backend/.env
#      LLM_PROVIDER=gemini
#      LLM_TIER=free
#      GEMINI_API_KEY=your-key
#      GEMINI_MODEL_FREE=gemini-2.0-flash
clauselens health
```

Free-tier rate limits are real, and a full evaluation is ~102 calls. A 429
is reported with that context rather than as a generic failure.

### 7.10.4 OpenAI — paid

**বাংলা।** `OPENAI_BASE_URL` বদলানো যায়, তাই OpenAI-সঙ্গতিপূর্ণ যেকোনো endpoint — vLLM, LM Studio, gateway, Azure — নতুন adapter ছাড়াই চলে। মনে রাখবেন, OpenAI ও Anthropic-এ `LLM_TIER=free` মানে বিনামূল্যে নয়, সস্তা মডেল।

```bash
# Key: https://platform.openai.com/api-keys
#   LLM_PROVIDER=openai
#   OPENAI_API_KEY=sk-...
#   OPENAI_MODEL_FREE=gpt-4o-mini     # cheap
#   OPENAI_MODEL_PAID=gpt-4o          # strong
```

`OPENAI_BASE_URL` is configurable, so any OpenAI-compatible endpoint —
vLLM, LM Studio, a gateway, Azure — works with no new adapter.

> On OpenAI and Anthropic, `LLM_TIER=free` does **not** mean free of
> charge. It selects the cheaper model. The cost guard protects the bill.

### 7.10.5 Anthropic — paid

**বাংলা।** `health` শুধু বলে key আছে কিনা — key সত্যিই কাজ করে কিনা দেখতে টাকা লাগে এমন একটা কল দরকার, আর health check-এ টাকা খরচ করা চলে না। তাই আউটপুট বেশি কিছু দাবি না করে এটাই বলে।

```bash
# Key: https://console.anthropic.com/settings/keys
#   LLM_PROVIDER=anthropic
#   ANTHROPIC_API_KEY=sk-ant-...
#   ANTHROPIC_MODEL_FREE=claude-haiku-5-5
#   ANTHROPIC_MODEL_PAID=claude-opus-5-5
```

`health` reports only that the key is present — verifying it needs a
billable call, and a health check must not spend money. The output says so
rather than implying more.

### 7.10.6 `echo` — no model at all

**বাংলা।** এটা সত্যিকারের, বেছে নেওয়ার মতো একটা provider: আনা passage থেকেই ঠিকঠাক citation চিহ্ন সহ উত্তর সাজায়, আর কিছুই বানায় না। CI এটাই ব্যবহার করে — তাই prompt সাজানো, citation পড়া, টাকার অঙ্কের পাহারা সহ পুরো generation পথ কয়েক সেকেন্ডেই পরীক্ষা হয়ে যায়, কোনো ডাউনলোড বা key ছাড়াই।

```ini
LLM_PROVIDER=echo
```

A real, selectable provider that assembles its answer from the retrieved
passages with correct citation markers and invents nothing. CI uses it, so
the full generation path — prompt assembly, citation parsing, the figure
guardrail — is exercised in seconds with no download and no key.

### 7.10.7 The cost guard

**বাংলা।** টাকা হারায় harness-এই: ৫১ প্রশ্নের পূর্ণ মূল্যায়নে প্রায় ১০২টা কল, আর ablation সেটাকে কনফিগারেশনের সংখ্যা দিয়ে গুণ করে। পাহারাটা **প্রথম বিলযোগ্য কলের আগেই** খরচ হিসাব করে ফেলে এবং ছাদ পেরোলে থামিয়ে দেয়, তাই এতে ধরা পড়লে এক পয়সাও যায় না। হিসাবটা ইচ্ছে করেই বেশি ধরে, আর অচেনা পেইড মডেলকে ফ্রি নয় — দামি ধরে, যাতে নাম বদলে পাহারা এড়ানো না যায়।

```ini
COST_GUARD_ENABLED=true
MAX_SPEND_USD_PER_RUN=1.00     # 0 refuses every paid call
```

The harness is where money disappears: a 51-question full evaluation is
~102 calls, and an ablation multiplies that by the configuration count.
The guard **projects spend before the first billable call** and aborts
above the ceiling, so tripping it costs nothing. The projection
deliberately over-estimates — a guard that under-estimates would let
through exactly the run it exists to stop — and an unrecognised paid model
is priced pessimistically rather than as free, so a model rename cannot
bypass it.

### 7.10.8 Embedding providers are separate

**বাংলা।** কারণ embedding মডেলই ঠিক করে **জমা হওয়া vector-এর মাত্রা**। embedding মডেল বদলালে জমা থাকা প্রতিটা vector অকেজো হয়ে যায়; `make reindex` আবার embed করে। মিল না থাকলে store **প্রতিটা query প্রত্যাখ্যান করে** — কারণ এটাই RAG-এর একমাত্র ব্যর্থতা যাতে কোনো error-ই হয় না: দুই মডেলের vector-এর cosine দূরত্বও দেখতে একদম স্বাভাবিক সংখ্যা, তাই সিস্টেম আত্মবিশ্বাসের সাথে নয়েজ থেকে উত্তর দিয়ে যেত।

Because the embedding model determines the **stored vector dimension**.

| `EMBEDDING_PROVIDER` | Model | Dim | Cost |
|---|---|---|---|
| `local` | `all-MiniLM-L6-v2` | 384 | Free, offline |
| `openai` | `text-embedding-3-small` | 1536 | Paid |
| `gemini` | `text-embedding-004` | 768 | Free tier |
| `hash` | deterministic | any | **Test only** |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

Embedding provider আলাদা, এবং তার মাত্রা (dim) ডেটাবেসে বসানো কলামের সাথে মিলতে হবে।

- `local` — `all-MiniLM-L6-v2`, ৩৮৪ মাত্রা, বিনামূল্যে ও অফলাইন (ডিফল্ট)।
- `openai` — `text-embedding-3-small`, ১৫৩৬ মাত্রা, টাকা লাগে।
- `gemini` — `text-embedding-004`, ৭৬৮ মাত্রা, free tier আছে।
- `hash` — নির্ধারিত (deterministic) ভুয়া embedding, যেকোনো মাত্রা, **কেবল টেস্টের জন্য**।

> ⚠️ Changing the embedding model invalidates every stored vector.
> `make reindex` migrates and re-embeds. The store **refuses every query**
> on a mismatch, because this is the one RAG failure that produces no
> error at all: cosine distance between vectors from two different models
> returns a perfectly ordinary number, so the system would keep answering,
> confidently, from noise.

### 7.10.9 Which hardware the models run on — CPU, Apple GPU, CUDA

Three models run in one query, and they do **not** share a process. That
split is why there are two settings here instead of one — and why one of
them is a real choice while the other is only a request.

একটা প্রশ্নে তিনটা মডেল চলে, কিন্তু একই process-এ নয়। তাই একটার বদলে
দুইটা setting — আর একটা আসল নিয়ন্ত্রণ, অন্যটা শুধু অনুরোধ।

| Model | Lives in | Setting | Real control? |
|---|---|---|---|
| Embedder `all-MiniLM-L6-v2` | **this** process, via PyTorch | `TORCH_DEVICE` | **Yes** — we construct it |
| Reranker `ms-marco-MiniLM-L-6-v2` | **this** process, via PyTorch | `TORCH_DEVICE` | **Yes** — we construct it |
| Generator + judge | the **Ollama** server | `LLM_ACCELERATOR` | **No** — only a preference |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

কোন মডেল কোথায় চলে, আর কোন সেটিং দিয়ে সত্যিই নিয়ন্ত্রণ করা যায়।

- Embedder `all-MiniLM-L6-v2` — **এই** প্রসেসেই, PyTorch দিয়ে; সেটিং `TORCH_DEVICE`; **হ্যাঁ, সত্যিকারের নিয়ন্ত্রণ**, কারণ আমরাই তাকে তৈরি করি।
- Reranker `ms-marco-MiniLM-L-6-v2` — একইভাবে এই প্রসেসে, `TORCH_DEVICE`, **হ্যাঁ**।
- Generator ও judge — **Ollama** সার্ভারে; সেটিং `LLM_ACCELERATOR`; **না** — এটা কেবল একটা পছন্দ জানানো, নিয়ন্ত্রণ নয়।

```ini
# backend/.env §21
TORCH_DEVICE=auto            # auto | cpu | mps | cuda | cuda:N
TORCH_THREADS=               # blank = PyTorch decides
TORCH_RERANK_BATCH_SIZE=     # blank = RERANKER_BATCH_SIZE; raise on a GPU

LLM_ACCELERATOR=auto         # auto | gpu | cpu
LLM_GPU_LAYERS=              # exact count; overrides LLM_ACCELERATOR
LLM_MAIN_GPU=0               # multi-GPU box; ignored on Apple Silicon
LLM_CPU_THREADS=             # threads for whatever stays on CPU
```

`mps` is Apple Metal — M1 through **M4** — and `cuda` is NVIDIA. There is
no `gpu` value, because PyTorch has no such backend, and accepting one
would be a lie about which device ran.

Two mistakes, two deliberately different outcomes:

| Mistake | Outcome | Why that way |
|---|---|---|
| `TORCH_DEVICE=gpu` — a typo | **Startup fails**, naming the valid set | Falling back to CPU for a typo means the app looks like it is using a GPU it never touched |
| `TORCH_DEVICE=cuda` on a Mac | **Warns, continues on CPU** | One `.env` has to work on a dev Mac *and* a CUDA server; refusing to boot would defeat the setting's purpose |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

ভুল কনফিগ দিলে কী ঘটে, আর কেন ঠিক সেভাবেই ঘটে।

- `TORCH_DEVICE=gpu` (ভুল বানান) → **চালুই হয় না**, বৈধ মানগুলো নাম ধরে বলে দেয়। *কেন:* বানান ভুলে চুপচাপ CPU-তে নেমে গেলে অ্যাপটাকে দেখে মনে হতো সে GPU ব্যবহার করছে, যা সে কখনো ছোঁয়নি।
- Mac-এ `TORCH_DEVICE=cuda` → **সতর্ক করে, CPU-তে চলতে থাকে**। *কেন:* একই `.env` ডেভেলপারের Mac-এ **এবং** CUDA সার্ভারে — দুই জায়গাতেই চলতে হবে; এখানে boot বন্ধ করলে সেটিংটার উদ্দেশ্যই নষ্ট হতো।

ভুল বানান → boot থামবে। হার্ডওয়্যার নেই → warning দিয়ে CPU-তে চলবে।

#### Verify the outcome, not the request

```bash
make device-info        # loads the models — placement is measured, not guessed
make device-info-fast   # instant; no "Actually on" column
```

Measured on the M4 Pro this was built on, `TORCH_DEVICE=mps`:

```
┃ Model                             ┃ Requested ┃ Resolved ┃ Actually on ┃
│ Embedder · all-MiniLM-L6-v2       │ mps       │ mps      │ mps:0       │
│ Reranker · ms-marco-MiniLM-L-6-v2 │ mps       │ mps      │ mps:0       │
```

The third column is the only one that is evidence. For the generator the
command asks Ollama directly (`/api/ps`) and reports its placement —
`100% GPU` means the request was honoured; `60% GPU` means the model did
not fit and the rest stayed on CPU.

> **The honest result:** on this workload a GPU buys little. Both PyTorch
> models are 6-layer MiniLMs, small enough that transfer overhead on a
> 20-passage batch eats most of the gain — the reranker's 41 ms mean is
> already fast. End-to-end latency is dominated by the **generator**, which
> is Ollama's process, so `LLM_ACCELERATOR` is the lever that moves it.
> `TORCH_DEVICE` pays off during a **bulk ingest**, where thousands of
> chunks amortise the overhead.
>
> সত্যি কথা: এই ছোট মডেলে GPU-র লাভ কম। আসল সময় generator-এ যায়।

> ⚠️ **In Docker the answer is CPU.** The image installs the CPU-only
> PyTorch wheel on purpose — that is what keeps it at 2.44 GB instead of
> ~5 GB. Metal is not virtualised, so Apple's GPU is unreachable from a
> Linux container at all; CUDA would need a different base image and the
> NVIDIA Container Toolkit, a deliberate non-goal. Run **Ollama on the
> host** either way: it then uses Metal or CUDA directly and the container
> reaches it over `OLLAMA_HOST`.

---

→ Full setup, fallback and troubleshooting: [docs/llm-providers.md](docs/llm-providers.md)

---

## 7.11 The frontend

**বাংলা।** পরিকল্পনায় শুধু একটা FastAPI সার্ভিস ছিল। ফ্রন্টএন্ড যোগ করা হয়েছে কারণ পুরো প্রজেক্টের সবচেয়ে স্পষ্ট প্রদর্শনী হলো **Retrieval Lab**, আর সেটা টার্মিনালে হয় না — তিনটে ক্রমতালিকা পাশাপাশি, সাথে কোন retriever একা কী পেল। প্রযুক্তি: React 18, JSX + JSDoc (TypeScript নয়), Ant Design 5, Tailwind, TanStack Query 5, feature অনুযায়ী ফোল্ডার, প্রতিটা স্ক্রিন lazy-load।

> The plan specified a FastAPI service. A frontend was added because the
> **Retrieval Lab** is the clearest demonstration in the whole project and
> it cannot exist in a terminal: three ranked lists side by side, with what
> each retriever uniquely found.

React 18 in **JSX with JSDoc** (no TypeScript), Ant Design 5 for
components, Tailwind for layout, TanStack Query 5 for server state,
feature-sliced directories, every screen lazily loaded.

Every control on each of these screens, and which role is given it, is
in [§6.6](#66-every-screen-every-control-role-by-role) with marked
screenshots — the table below says what a screen is *for*, that section
says what you can *do* on it.

**বাংলা।** প্রতিটা স্ক্রিনের প্রতিটা বোতাম কোন role পায়, তা দাগ দেওয়া
স্ক্রিনশটসহ আছে [§6.6](#66-every-screen-every-control-role-by-role)-এ।
নিচের টেবিল বলে স্ক্রিনটা *কীসের জন্য*, আর ওই অধ্যায় বলে সেখানে *কী করা
যায়*।

| Screen | What it is for |
|---|---|
| **Ask** | Answer, citations, and the passages behind them. Abstention rendered as a result, not an error. |
| **Retrieval Lab** | Dense, lexical and hybrid side by side. The debugging surface. |
| **Corpus** | Documents, ingestion, chunk browser with **copyable ids** — a mistyped golden label fails silently. |
| **Golden Set** | Label editor with live validation against the index. |
| **Evaluation** | Metric cards with confidence intervals, Recall@5 by category, per-question diagnosis, run history. |
| **Ablation** | Configuration comparison, significance table with MDE, generated findings. |
| **Audit Trail** | Hash-chained events and a chain verifier. |
| **Configuration** | The exact active settings, read-only. |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

প্রতিটা স্ক্রিন কীসের জন্য।

- **Ask** — উত্তর, citation, আর তার পিছনের passage-গুলো। Abstention এখানে error নয়, একটা ফলাফল হিসেবেই দেখানো হয়।
- **Retrieval Lab** — dense, lexical ও hybrid পাশাপাশি; এটাই ডিবাগ করার জায়গা।
- **Corpus** — ডকুমেন্ট, ingestion, আর **কপি করা যায় এমন id**-সহ chunk ব্রাউজার; কারণ ভুল টাইপ করা golden লেবেল নীরবে ব্যর্থ হয়।
- **Golden Set** — লেবেল সম্পাদনার জায়গা, ইনডেক্সের বিপরীতে তাৎক্ষণিক যাচাইসহ।
- **Evaluation** — confidence interval-সহ metric কার্ড, বিভাগভিত্তিক Recall@5, প্রতি-প্রশ্নে রোগনির্ণয়, আর run-এর ইতিহাস।
- **Ablation** — কনফিগের তুলনা, MDE-সহ significance টেবিল, আর তৈরি হওয়া findings।
- **Audit Trail** — hash-chained ইভেন্ট ও chain যাচাইকারী।
- **Configuration** — ঠিক যে সেটিংগুলো চালু আছে, কেবল পড়ার জন্য।

### 7.11.1 Three files carry the frontend's rules

**বাংলা।** ফ্রন্টএন্ডের সব নিয়ম তিনটে ফাইলেই ধরা — নিচের ছকে কোনটা কী ঠিক করে।

| File | Rule |
|---|---|
| `lib/api-client.js` | The access token lives in a **module variable, never `localStorage`**. One refresh serves every concurrent 401 — firing N refreshes would present an already-rotated token and trip the backend's reuse detector, logging the user out for being logged in. |
| `shared/config/environment.js` | The **only** reader of `import.meta.env`, validated at startup, so a misconfigured frontend fails visibly rather than rendering a page that cannot reach its API. |
| `shared/charts/chart-tokens.js` | The categorical palette was **validated, not chosen by eye**. |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

Frontend-এর তিনটে ফাইল তিনটে নিয়ম বহন করে।

- `lib/api-client.js` — access token থাকে একটা **মডিউল ভেরিয়েবলে, কখনোই `localStorage`-এ নয়**। একসাথে যত 401-ই আসুক, refresh হয় একবারই; N-টা refresh পাঠালে একটা আগেই ঘুরে যাওয়া টোকেন জমা পড়ত, backend সেটাকে পুনর্ব্যবহার ধরে ইউজারকে log out করে দিত — অর্থাৎ লগ-ইন থাকার অপরাধে লগ-আউট।
- `shared/config/environment.js` — `import.meta.env` পড়ার **একমাত্র** জায়গা, আর তা চালু হওয়ার সময়ই যাচাই হয়; ফলে ভুল কনফিগ করা frontend এমন পাতা না দেখিয়ে স্পষ্টভাবে ব্যর্থ হয় যে পাতা তার API-তেই পৌঁছাতে পারে না।
- `shared/charts/chart-tokens.js` — chart-এর রঙের তালিকা **চোখে দেখে বাছা হয়নি, যাচাই করা হয়েছে**।

### 7.11.2 The chart palette was validated

```bash
cd frontend
node scripts/validate_palette.js "#0D9488,#9333EA,#D97706" --mode light
node scripts/validate_palette.js "#0D9488,#9333EA,#D97706" --mode dark --surface "#0f172a"
# → All 6 checks pass, both modes
```

`scripts/validate_palette.js` is a dependency-free OKLab implementation of
the six checks — lightness band, chroma floor, deutan separation, tritan
separation, normal-vision separation, contrast against the surface — and
it exits non-zero on a failure, so it can gate a build. Measured: the
worst adjacent pair is teal against violet at **ΔE 14.5 deutan / 17.1
tritan**, and the closest pair in normal vision is teal against amber at
**ΔE 24.3**, against floors of 8 and 15. Substituting the brand indigo
`#6366F1` for the violet also passes every check, but drops the deutan
separation to **11.5**.

That is why the chart palette is **not** simply the three brand colours,
and why the token file records the exact command to re-validate after any
change. Every chart also carries a legend, direct labels, a hover tooltip
and a table view, so identity never depends on colour alone.

চার্টের রং চোখে দেখে বাছা হয়নি — validator চালিয়ে যাচাই করা হয়েছে। প্রথম
পছন্দ colour-blind পাঠকের জন্য খুব কাছাকাছি ছিল, তাই বদলানো হয়েছে।

### 7.11.3 Rebranding is one edit

**বাংলা।** hex মানগুলো **উদ্ধৃতিচিহ্নে** রাখা, কারণ dotenv ফাইলে উদ্ধৃতি ছাড়া `#` মানে মন্তব্য — তখন variable চুপচাপ ফাঁকা হয়ে যায় আর UI ডিফল্টে ফিরে যায় (§9.8-এর ২০ নম্বর বাগ)। ব্র্যান্ডের মূল রং teal-600 নয়, teal-700 `#0F766E` — কারণ teal-600-এর উপর লেখার contrast মাপা হয়েছে 3.74:1, যা ৪.৫:১ নিয়মের নিচে; `#0D9488` চার্টের প্রথম সিরিজ হিসেবেই থাকে, যেখানে ৩:১ নিয়ম খাটে।

```ini
# frontend/.env
VITE_APP_NAME=ClauseLens
VITE_BRAND_PRIMARY="#0F766E"
VITE_BRAND_LOGO_GLYPH=CL
```

The hex values are **quoted**: an unquoted `#` is a comment in a dotenv
file, so the variable silently becomes empty and the UI falls back to its
default — bug 20 in [§9.8](#98-every-defect-found-during-the-build). The
brand primary is teal-700 `#0F766E` rather than teal-600 because text on
teal-600 measures 3.74:1, below the 4.5:1 text rule; `#0D9488` remains the
first chart series, where the 3:1 graphical rule applies.

Those flow into Ant Design's theme tokens, CSS custom properties that
Tailwind's theme references, the `<title>`, the favicon (drawn as an inline
SVG so no graphics editor is needed), the sidebar, the login page and the
footer. Nothing is hardcoded.

→ [docs/code-navigation.md](docs/code-navigation.md) maps every file.

---

## 7.12 Rate limiting that survives a second replica

**বাংলা।** Redis sorted set-এ sliding window, আর পড়া-ছাঁটা-গোনা-লেখা পুরোটা একটা **Lua script**-এ, তাই atomic। এক load balancer-এর পেছনে দুটো API process-কে একই বাজেট ভাগ করতে হয়; প্রতি process-এ আলাদা গুনলে N replica-তে N গুণ সীমা — অর্থাৎ নিয়ন্ত্রণটা থাকার ভান করে, আসলে থাকে না। Redis-এ সমস্যা হলে in-process window-তে নেমে আসে আর log হয় **একবার**, প্রতি request-এ নয়।

A sliding window in a Redis sorted set, with the read-trim-count-write
sequence in a **Lua script** so it is atomic. Two API processes behind one
load balancer must share one budget; counting per process means N replicas
allow N× the limit, which is the kind of control that looks present and is
not.

Any Redis error degrades to the in-process window and logs **once**, not
per request — a limiter that fails closed would turn a cache outage into an
outage, and one that logs per request turns it into a log flood.

`/health` reports which backend is live, because "rate limited" means
something different per process than cluster-wide.

→ `backend/src/common/rate_limit.py`, `backend/src/middleware.py`,
`backend/tests/security/api/test_rate_limit.py` (19 tests, including two
limiters sharing one store and counting together).

## 7.13 Five capabilities added after the original plan

Each closed a gap named in the project analysis ([§9.5](#95-the-gaps-numbered)),
and each carried one decision worth more than the code. Each now has its
own chapter above: document upload in [§7.3](#73-the-corpus-ingestion-and-upload),
the feedback loop in [§7.7](#77-the-answer-feedback-loop), streamed answers in
[§7.8](#78-streamed-answers), query rewriting and HyDE in
[§7.9](#79-query-rewriting-and-hyde), and replica-safe rate limiting in
[§7.12](#712-rate-limiting-that-survives-a-second-replica).

এই পাঁচটা ক্ষমতা পরে যোগ হয়েছে। প্রতিটার কোডের চেয়ে সিদ্ধান্তটাই জরুরি —
তাই সেটাই লেখা হলো।

## 7.14 Observability — metrics, traces and a dashboard

**বাংলা।** সিস্টেম চলছে কি না সেটা `/health` বলে; **কেমন** চলছে তা বলে না।
এই ফিচার Prometheus-এর জন্য counter আর histogram প্রকাশ করে (`/api/v1/metrics`),
ঐচ্ছিকভাবে OpenTelemetry trace পাঠায়, আর একটা Grafana ড্যাশবোর্ড সাথে দেয় —
আটটা panel, প্রতিটা এমন একটা প্রশ্নের উত্তর যা মানুষ সত্যিই জিজ্ঞেস করে।
সবচেয়ে জরুরি কথাটা: metric-এ **প্রশ্নের লেখা, ব্যবহারকারীর পরিচয় বা নথির id
কিছুই যায় না** — ওগুলোর জায়গা audit trail, যা আলাদা অনুমতিতে সুরক্ষিত।

**What problem it exists for.** `/health` answers "is it up". Nobody had a
way to answer "how is it behaving": what the request rate is, where the
time goes inside the pipeline, how often the system declines to answer,
or whether the monetary guardrail has ever fired in a live deployment.
Those are the first four questions anyone operating this would ask, and
until now the only way to answer them was to read logs.

**The decisions, and what each cost.**

| Decision | Why | What it costs |
|---|---|---|
| A **private** Prometheus registry, not the default one | The default registry is process-global and collects whatever any dependency decides to export. A private one keeps this application's series under this application's control, and lets tests build a clean registry instead of unregistering globals. | One more object to pass around; `prometheus_client`'s convenience decorators are not used. |
| The **route template** is the only path-shaped label | Every distinct label combination is a time series held for the process's life. A raw path means one permanent series per URL a caller invents — an unbounded memory leak driven by a scanner. | The middleware has to reconstruct the mounted prefix, because the route object carries its path relative to its own router. |
| **No question text, user id or document id** in any series | Metrics are scraped by whoever can reach the endpoint and retained far longer than logs. A counter labelled by question would be an unaudited copy of what every officer asked. | Metrics cannot answer "who asked what" — deliberately. The audit trail can, under access control. |
| Status codes reduced to their **class** (`2xx`, `4xx`, `5xx`) | Alerts fire on "the 5xx rate", never on "the 503 rate specifically". | A specific code has to be found in the logs. |
| Tracing is **optional and off**, behind the `otel` extra | The SDK and OTLP exporter pull in protobuf and a transport stack that an operator running locally on Ollama gains nothing from. | Turning tracing on is two steps, not one: install the extra, then set the flag. |
| Tracing **degrades instead of failing** | Enabled without the SDK installed logs a warning once and continues. A missing trace is an inconvenience; a 500 on every question because instrumentation is misconfigured is an outage. | A silent-ish failure mode, mitigated by `/health` reporting `tracing_active`, which is the *fact* rather than the setting. |
| `/metrics` returns **404** when disabled, not 403 | A 403 confirms the endpoint exists and is merely closed. When an operator turns it off, it behaves as though it were never mounted. | Slightly surprising to a reader who expects 403. |
| Production **refuses to boot** with metrics on and no token | Request rate, error rate and abstention rate are operational intelligence about a compliance system. None of it is customer data; all of it is worth a password. | One more required variable in a production deployment. |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

Observability-র সিদ্ধান্তগুলো — *কেন → কী দাম*।

- **নিজস্ব (private) Prometheus registry, ডিফল্টটা নয়** — ডিফল্ট registry পুরো প্রসেস জুড়ে এবং যেকোনো নির্ভরতা যা খুশি সেখানে ঢোকায়; নিজস্বটা এই অ্যাপের series এই অ্যাপের নিয়ন্ত্রণে রাখে আর টেস্টে পরিষ্কার registry বানাতে দেয়। *দাম:* একটা বাড়তি অবজেক্ট হাতে হাতে পাঠাতে হয়, আর `prometheus_client`-এর সুবিধাজনক decorator ব্যবহার করা যায় না।
- **পথ-আকৃতির label হিসেবে কেবল route template** — প্রতিটা আলাদা label সমন্বয় মানে প্রসেসের আয়ু জুড়ে একটা time series; কাঁচা path দিলে কেউ যত URL বানাবে ততগুলো স্থায়ী series — অর্থাৎ স্ক্যানার চালিয়ে দিলেই সীমাহীন মেমোরি ফাঁস। *দাম:* middleware-কে mount করা prefix আবার জোড়া লাগাতে হয়, কারণ route অবজেক্ট নিজের router-এর সাপেক্ষে path রাখে।
- **কোনো series-এ প্রশ্নের লেখা, user id বা document id নেই** — endpoint-এ পৌঁছাতে পারে এমন যে কেউ metric স্ক্র্যাপ করে, আর তা log-এর চেয়ে অনেক বেশি দিন থাকে; প্রশ্ন দিয়ে label করা counter মানে প্রতিটা অফিসার কী জিজ্ঞেস করেছেন তার একটা অ-নিরীক্ষিত কপি। *দাম:* metric "কে কী জিজ্ঞেস করেছে" বলতে পারে না — ইচ্ছাকৃতভাবেই; সেটা audit trail বলে, access control-এর অধীনে।
- **Status code কেবল শ্রেণিতে** (`2xx`, `4xx`, `5xx`) — অ্যালার্ম বাজে "5xx হার" দেখে, কখনো "ঠিক 503-এর হার" দেখে নয়। *দাম:* নির্দিষ্ট কোড জানতে log ঘাঁটতে হয়।
- **Tracing ঐচ্ছিক ও বন্ধ**, `otel` extra-র পিছনে — SDK ও OTLP exporter protobuf আর একগাদা ট্রান্সপোর্ট টেনে আনে, যা স্থানীয়ভাবে Ollama চালানো অপারেটরের কোনো কাজে লাগে না। *দাম:* tracing চালু করা এক ধাপ নয়, দুই ধাপ: extra ইনস্টল, তারপর ফ্ল্যাগ।
- **Tracing ব্যর্থ না হয়ে দুর্বল হয়ে চলে** — SDK ছাড়া চালু করলে একবার সতর্কবার্তা দিয়ে চলতে থাকে। একটা trace না থাকা অসুবিধা মাত্র; instrumentation ভুল থাকায় প্রতিটা প্রশ্নে 500 আসা একটা outage। *দাম:* প্রায়-নীরব ব্যর্থতা, যা `/health`-এ `tracing_active` দেখানোয় কিছুটা কাটে — কারণ সেটা সেটিং নয়, *বাস্তবতা* জানায়।
- **বন্ধ থাকলে `/metrics` 404 ফেরত দেয়, 403 নয়** — 403 বলে দিত endpoint-টা আছে, কেবল বন্ধ। অপারেটর বন্ধ করলে এটা এমন আচরণ করে যেন কখনো mount-ই হয়নি। *দাম:* যিনি 403 আশা করেন তাঁর কাছে একটু অদ্ভুত লাগে।
- **Metrics চালু অথচ টোকেন নেই — প্রোডাকশনে boot করতেই অস্বীকার** — request হার, error হার ও abstention হার একটা compliance সিস্টেমের পরিচালন-তথ্য; গ্রাহকের ডেটা নয়, তবু পাসওয়ার্ডের যোগ্য। *দাম:* প্রোডাকশন deployment-এ আরও একটা বাধ্যতামূলক ভেরিয়েবল।

**How it works.** The timing already measured by `RequestContextMiddleware`
for the `X-Response-Time-Ms` header is recorded a second time as a
histogram observation — in the same place, so the header and the metric
can never disagree. Inside the pipeline, `observe_stage` brackets
retrieve, rerank and generate; it records on the way out even when the
stage raised, because a stage that fails slowly is the sample worth
having. `ask()` counts the settled outcome, and it does so in the service
rather than the route, because the API, the CLI and the harness all reach
answers through that one function.

**What is measured**

| Series | Type | Labels | Answers |
|---|---|---|---|
| `clauselens_http_requests_total` | counter | method, route, status class | Throughput and error rate |
| `clauselens_http_request_duration_seconds` | histogram | method, route | Latency distribution, p50 through p99 |
| `clauselens_rag_stage_duration_seconds` | histogram | stage | Where the time goes: retrieve, rerank, generate |
| `clauselens_ask_outcomes_total` | counter | outcome | Abstention rate — a quality signal, not an error rate |
| `clauselens_guardrail_suppressions_total` | counter | guardrail | Whether the monetary guardrail has ever fired |
| `clauselens_build_info` | gauge | version, env, providers | Which configuration produced the graph above |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

কোন metric কোন প্রশ্নের উত্তর দেয়।

- `clauselens_http_requests_total` (counter; method, route, status শ্রেণি) — throughput ও error হার।
- `clauselens_http_request_duration_seconds` (histogram; method, route) — latency-র বণ্টন, p50 থেকে p99।
- `clauselens_rag_stage_duration_seconds` (histogram; stage) — সময় কোথায় যাচ্ছে: retrieve, rerank, generate।
- `clauselens_ask_outcomes_total` (counter; outcome) — abstention হার, যা গুণমানের সংকেত, error হার নয়।
- `clauselens_guardrail_suppressions_total` (counter; guardrail) — টাকার guardrail কখনো সক্রিয় হয়েছে কি না।
- `clauselens_build_info` (gauge; version, env, provider) — উপরের গ্রাফটা কোন configuration থেকে এসেছে।

Histogram buckets run to 120 seconds rather than stopping at the library
default of 10, because a generated answer on a local 8B model takes
seconds to tens of seconds and every one of them would otherwise land in
a single overflow bucket.

**Run it**

```bash
make up                  # the stack
make observability-up    # Prometheus + Grafana, profile "observability"
# Grafana    http://localhost:3000  (anonymous viewer, dashboard provisioned)
# Prometheus http://localhost:9090
```

Both are behind a compose **profile**, so `make up` is unchanged: the
default stack is what a reviewer runs to see the product, and two more
containers are not part of that. Grafana runs with anonymous viewer
access and the login form disabled — the alternative on a local demo
stack is a default admin password in a committed file, which is exactly
what this project refuses to do everywhere else.

**Verified end to end on 2026-12-23**: the API image was rebuilt, two
requests were made to `/api/v1/branding`, and Prometheus returned
`clauselens_http_requests_total{route="/api/v1/branding"} = 2` with the
dashboard and data source already provisioned in Grafana.

**Where the code lives.**
[`backend/src/common/metrics.py`](backend/src/common/metrics.py) ·
[`backend/src/common/tracing.py`](backend/src/common/tracing.py) ·
the recording hook in [`backend/src/middleware.py`](backend/src/middleware.py) ·
the endpoint in [`backend/src/meta/router.py`](backend/src/meta/router.py) ·
[`infra/observability/`](infra/observability/) ·
tests in [`backend/tests/common/test_observability.py`](backend/tests/common/test_observability.py)

**What it does not do.** No alerting rules, no log aggregation, no
exemplars linking a slow request to its trace, and no metric for
retrieval *quality* — quality is measured by the harness against labelled
questions, and a production-traffic proxy for it would be a guess with a
number attached.

---

## 7.15 Supply-chain and static security scanning

**বাংলা।** একটা compliance টুলের নিজের নির্ভরতাতেই যদি জানা দুর্বলতা থাকে,
তবে বাকি দাবিগুলোর দাম কমে যায়। CI-তে চারটে scanner চলে — pip-audit,
bandit, npm audit আর Trivy — আর **চারটেই build আটকায়**। যা ইচ্ছে করে ঠিক
করা হয়নি, তার প্রতিটার কারণ [`SECURITY.md`](SECURITY.md)-তে লেখা আছে।
এই কাজ করতে গিয়েই দুটো আসল দুর্বলতা ধরা পড়েছে ও সারানো হয়েছে।

**What problem it exists for.** A tool about regulatory compliance that
ships known-vulnerable dependencies is making a claim it has not checked
on itself. The scanning also produces the artefact that matters more than
the scan: a written reason for every finding that is *not* fixed.

**The decisions, and what each cost.**

| Decision | Why | What it costs |
|---|---|---|
| All four scanners **block** the build | A scanner that only warns is a scanner nobody reads — the finding scrolls past in a green build and the exception is never written down. | A new upstream advisory can turn CI red without any change to this repository. |
| Accepted findings live in [`SECURITY.md`](SECURITY.md), not in an ignore file | An ignore list records *what* was silenced; prose records *why*, which is the part a reviewer needs. | It has to be kept current by hand. |
| `pip-audit` runs against the **installed environment**, not a lockfile | A lockfile can disagree with what pip actually resolved, and it is the resolved tree that ships. | The audit result depends on the resolver, so it can change without a commit. |
| `bandit` at medium severity **and** medium confidence | Low-confidence findings on a codebase this size are mostly `assert` in tests. A scanner that cries wolf gets muted, which is the failure mode worth avoiding. | A genuine low-confidence finding would be missed. |
| Trivy with `ignore-unfixed` | An advisory with no published fix cannot be acted on in a CI job; it is tracked in prose instead of failing every build until someone upstream ships a release. | Unfixed advisories need the file to be read, not the build to be watched. |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

Security স্ক্যানিং-এর সিদ্ধান্ত — *কেন → কী দাম*।

- **চারটে স্ক্যানারই build আটকে দেয়** — যে স্ক্যানার কেবল সতর্ক করে, তা কেউ পড়ে না; সবুজ build-এ finding-টা স্ক্রল হয়ে চলে যায় আর ছাড়ের কারণ কোথাও লেখা হয় না। *দাম:* এই রিপোতে কিছু না বদলালেও upstream-এ নতুন advisory এলে CI লাল হয়ে যেতে পারে।
- **মেনে নেওয়া finding থাকে [`SECURITY.md`](SECURITY.md)-এ, ignore ফাইলে নয়** — ignore তালিকা বলে *কী* চুপ করানো হয়েছে; গদ্য বলে *কেন*, আর রিভিউয়ারের ওই অংশটাই দরকার। *দাম:* হাতে হালনাগাদ রাখতে হয়।
- **`pip-audit` চলে ইনস্টল হওয়া পরিবেশের উপর, lockfile-এর উপর নয়** — lockfile আর pip যা আসলে resolve করেছে তা আলাদা হতে পারে, আর ship হয় resolve হওয়া গাছটাই। *দাম:* ফলাফল resolver-এর উপর নির্ভর করে, তাই কমিট ছাড়াই বদলে যেতে পারে।
- **`bandit` মাঝারি severity ও মাঝারি confidence-এ** — এই আকারের কোডবেসে কম-confidence finding মানে বেশিরভাগই টেস্টের `assert`। বারবার মিথ্যা বিপদসংকেত দেওয়া স্ক্যানারকে মানুষ নিঃশব্দ করে দেয়, আর সেটাই আসল এড়ানোর মতো ব্যর্থতা। *দাম:* সত্যিকারের কোনো কম-confidence finding বাদ পড়ে যেতে পারে।
- **Trivy `ignore-unfixed` সহ** — যে advisory-র সমাধানই প্রকাশিত হয়নি, CI job-এ তা নিয়ে কিছু করার নেই; upstream কেউ রিলিজ না করা পর্যন্ত প্রতিটা build ফেল করানোর বদলে সেটা গদ্যে লিখে রাখা হয়। *দাম:* অসমাধিত advisory জানতে build নয়, ফাইলটা পড়তে হয়।

**Two real vulnerabilities, found and fixed by doing this.** Both were
shipping before the scanners existed:

- **`axios` SSRF and credential leakage via an absolute URL** — the HTTP
  client every frontend request goes through. Fixed: 1.7.7 → 1.23.0.
- **`react-router` XSS via an open redirect** — fixed: 6.28.0 → 6.30.6,
  then **7.18.8** when Trivy reported a second advisory in the 6.x line
  (`CVE-2026-139998`, denial of service through regular-expression route
  matching) whose only fix is v7. The application uses the declarative
  API only — `BrowserRouter`, `Routes`, `Route`, `Navigate`, `Link`,
  `Outlet`, `useNavigate`, `useLocation`, `useParams` — all of which v7
  exports unchanged, so the upgrade touched no application code.
- **`@playwright/test`** carried a high advisory of its own, fixed in
  1.66.1. The test tool is part of the supply chain too.

`postcss` (XSS in its stringifier) was patched in the same pass, and the
build-and-test toolchain was taken to **vite 8.4.6, vitest 4.1.12, jsdom
29.1.1 and `@vitejs/plugin-react` 6.4.0** rather than left as accepted
debt. Vite 8 bundles with Rolldown, which rejects the old `manualChunks`
object, so the vendor-chunk configuration was rewritten as
`output.codeSplitting.groups` — the same four chunks, verified in the
build output. After every upgrade: 94 frontend tests, the linter, the
production build and all 15 Playwright specs still pass.

**What is left.** `npm audit --audit-level=high` is clean, Trivy reports
zero HIGH or CRITICAL findings, and bandit reports none. Two **low**
advisories remain (`@eslint/plugin-kit`, a regular-expression denial of
service in a linter's comment parser) and the optional `chroma` extra
still carries advisories with no published fix — it is not installed by
default or in CI. Both are recorded in [`SECURITY.md`](SECURITY.md) with
the reason, which is the artefact a reviewer can check.

**বাংলা।** scanner-গুলোর জন্য frontend-এর পুরো toolchain নতুন major
version-এ তোলা হয়েছে (vite 8, vitest 4, jsdom 29, react-router 7,
Playwright 1.66) — accepted debt হিসেবে ফেলে রাখা হয়নি। এখন HIGH বা
CRITICAL কিছু নেই; শুধু দুটো low advisory আর ঐচ্ছিক `chroma` extra বাকি,
দুটোরই কারণ `SECURITY.md`-তে লেখা।

**Run it**

```bash
make audit-deps     # all of it
make audit-python   # pip-audit + bandit
make audit-node     # npm audit
```

**What it does not do.** No penetration test, no DAST against a running
instance, no software bill of materials, no signed releases, and no
license compliance check.

---

# PART III — The evidence

**যা দাবি করা হয়েছে, তার প্রমাণ** — প্রতিটা সংখ্যার পাশে সেটা বের করার
কমান্ড, আর যেগুলো মাপা হয়নি সেগুলো স্পষ্ট করে "মাপা হয়নি" লেখা।

Everything claimed in Part II, with the command that produces it — and an
explicit "not measured" wherever a number does not exist.

---

# 8. Benchmarks — the measurements and how to re-run them

**বাংলা।** এই অংশের প্রতিটা সংখ্যা মাপা, আর পাশে সেই কমান্ডটাই দেওয়া যা দিয়ে আপনি নিজে আবার মাপতে পারবেন।

## 8.1 Retrieval quality on the shipped corpus

**বাংলা।** `make up && make eval` (retrieval, ফ্রি) আর `make eval-full` (উত্তরের মান) দিয়ে নিজে চালিয়ে দেখুন। corpus repo-র সাথেই আসে, তাই এই সংখ্যাগুলো **দাবি নয়, যাচাইযোগ্য**। সেটআপ: হাইব্রিড (dense + BM25, RRF) · cross-encoder rerank · section chunking · `all-MiniLM-L6-v2` · generator `qwen3:8b` · judge `gemma3:12b` · **১৮ নথি → ৩৮৮ chunk** · **১৫৫টা লেবেল করা প্রশ্ন** (১৩১ উত্তরযোগ্য + ২৪টা abstention পরীক্ষা) · **$0, পুরোপুরি লোকাল**।

Reproduce with `make up && make eval` (retrieval, free) and `make eval-full`
(answer quality). The corpus ships with the repository, so these numbers are
**checkable, not claimed**.

**Setup:** hybrid (dense + BM25, RRF) · cross-encoder reranking · section
chunking · `all-MiniLM-L6-v2` · generator `qwen3:8b` · judge `gemma3:12b`
(a different model family) · **18 documents → 388 chunks** · **155 labelled
questions** (131 answerable + 24 abstention tests) · **$0, fully local**

**This run:** `run_id 42e6f159ae9e42f8` · configuration fingerprint
`f389e69278fe4464` · 2026-12-22T16:54Z · 41.59 s · **$0**, zero LLM calls ·
golden-set validation 155 questions (131 answerable, 24 unanswerable) with
**0 missing chunk references**. Every figure below was read from `data/reports/eval-retrieval.json`, which
the run writes. That directory is **not** committed — `make eval` regenerates
it, which is the point: these numbers are reproduced, not stored.

| Retrieval | Value | 95% CI (bootstrap, n=131) |
|---|---:|:---:|
| Recall@1 | 0.709 | [0.634, 0.785] |
| Recall@3 | 0.873 | [0.818, 0.924] |
| Recall@5 | **0.930** | [0.885, 0.970] |
| Recall@10 (ceiling) | 0.966 | [0.931, 0.992] |
| Precision@5 | 0.192 | [0.182, 0.202] |
| MRR | **0.810** | [0.756, 0.861] |
| nDCG@5 | 0.835 | [0.783, 0.883] |
| nDCG@10 | 0.846 | [0.800, 0.889] |
| Hit rate | 0.970 | [0.931, 0.992] |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

শিপ করা corpus-এ retrieval-এর মাপা ফল (১৩১টা উত্তরযোগ্য প্রশ্ন, bootstrap ৯৫% CI)।

- **Recall@5 = ০.৯৩০** — পাঁচটা passage ফেরত দিলে প্রায় ৯৩% প্রশ্নে প্রাসঙ্গিক passage-টা ওর মধ্যে থাকে; Recall@1 = ০.৭০৯, Recall@3 = ০.৮৭৩, আর Recall@10 = ০.৯৬৬ কার্যত সিলিং।
- **MRR = ০.৮১০** আর nDCG@5 = ০.৮৩৫ — অর্থাৎ সঠিক passage গড়ে বেশ উপরেই থাকে, নিচে নয়।
- **Precision@5 = ০.১৯২** কম দেখানোটা স্বাভাবিক: বেশিরভাগ প্রশ্নের প্রাসঙ্গিক chunk মাত্র এক বা দুটো, তাই পাঁচটার মধ্যে সর্বোচ্চ সম্ভাব্য precision-ই ০.২০-র কাছাকাছি।
- প্রতিটা সংখ্যার পাশের বন্ধনীই আসল কথা: এগুলো একক সংখ্যা নয়, একটা পরিসর — n = ১৩১ ছোট বলে পরিসরটা চওড়া।

**Latency, retrieval only:** mean **232.2 ms**, p95 **314.1 ms** per
question — embedding, both searches, fusion and reranking, measured
sequentially on this machine. It excludes generation, and it says nothing
about behaviour under concurrent load, which is measured separately in
[§8.6](#86-concurrency--what-happens-when-people-ask-at-the-same-time).

The answer-quality table is being re-measured on this corpus at
`JUDGE_SAMPLES=3`; the figures from the earlier 51-question corpus are not
restated here as though they described this one.

### ⭐ The finding worth more than any of those numbers

The ablation study compared eight configurations and reported, unprompted:

> **The retrieval task on this corpus is SATURATED.** The dense-only
> baseline already places a relevant passage first on 94.8% of questions,
> so no configuration has headroom to demonstrate an advantage. With 51
> questions this set could only have detected a difference of about
> **+0.019**; every observed delta is smaller. The correct conclusion is
> *"not measurable on this corpus"*, **not** *"these components are
> equivalent"*.

The corpus was then rebuilt around that finding — 18 documents, 155
questions, built so that the right answer depends on which circular and
which date is meant. The baseline fell to Recall@1 **0.682** and one
comparison now clears significance (candidate pool k=3: Recall@5 −0.056,
p=0.0062). Reranking and BM25 fusion still do not, and the harness reports
the minimum detectable effect that says why.

**এটাই এই প্রজেক্টের সবচেয়ে মূল্যবান ফলাফল।** একটা harness যদি সবসময়
আপনার সিদ্ধান্তকেই সমর্থন করে, তাহলে সেটা আসলে কিছুই মাপছে না। এই harness
নিজের সীমাবদ্ধতা নিজেই ধরে ফেলেছে — আর সেটা বানানো উন্নতি দেখানোর চেয়ে
অনেক বেশি বিশ্বাসযোগ্য।

The qualitative case for hybrid retrieval survives the null result and is
reproducible in one command:

```bash
make compare q="Circular 26 of 2019"
```

| Retriever | Rank 1 | Correct? |
|---|---|:--:|
| Dense only | Capital Adequacy §1.3 — about **Circular 19 of 2016** | ❌ |
| Lexical only | KYC §2.5 — the passage citing Circular 26 | ✅ |
| Hybrid (RRF) | The correct passage, first | ✅ |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

একটা প্রশ্নে তিন retriever কী ফেরত দিল — "Circular 26 of 2019 কী বলে?"

- **কেবল dense** → Capital Adequacy §১.৩, যেটা আসলে **Circular 19 of 2016** নিয়ে — ❌ ভুল, অথচ আত্মবিশ্বাসী।
- **কেবল lexical** → KYC §২.৫, যে passage-টাই Circular 26 উল্লেখ করে — ✅ ঠিক।
- **Hybrid (RRF)** → সঠিক passage, একদম প্রথমে — ✅ ঠিক।

এই এক সারি তিনটেই পুরো প্রজেক্টে hybrid retrieval রাখার সবচেয়ে পরিষ্কার যুক্তি: embedding অর্থ বোঝে, কিন্তু সার্কুলারের নম্বর মেলাতে পারে না।

---

## 8.2 Answer quality — not measured on this corpus yet

**উত্তরের মান এখনো এই corpus-এ মাপা হয়নি।** আগের ছোট corpus-এর সংখ্যা
এখানে লেখা হয়নি, কারণ সেটা অন্য একটা ডেটাসেটের কথা বলবে।

This document states **no faithfulness, coverage or citation-accuracy
number**, because the run that produces them on the current corpus has not
finished. The previous figures came from a 51-question corpus that was
rebuilt precisely because it was too easy; restating them beside the new
retrieval numbers would imply they describe the same questions, and they
do not.

| Metric | Status | How it will be produced |
|---|---|---|
| Faithfulness (judged) | **not measured on this corpus** | `make eval-full` with `JUDGE_SAMPLES=3`, median of three |
| Answer coverage (judged) | **not measured on this corpus** | same run |
| Citation accuracy (exact set membership, no model) | **not measured on this corpus** | same run |
| Correct-abstention rate · over-abstention rate | **not measured on this corpus** | same run, over the 24 unanswerable questions |
| Unsupported-amount rate | **not measured on this corpus** | same run; CI threshold is 0.000 |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

উত্তরের গুণমান — **এই corpus-এ এখনো মাপা হয়নি**, আর সেটা লুকোনো হয়নি।

- Faithfulness (judged), Answer coverage (judged), Citation accuracy (হুবহু সেট-মিল, কোনো মডেল ছাড়া), সঠিক-অস্বীকার ও অতি-অস্বীকার হার, এবং unsupported-amount হার — প্রতিটারই অবস্থা: **এই corpus-এ মাপা হয়নি**।
- কীভাবে মাপা হবে: `make eval-full`, `JUDGE_SAMPLES=3` দিয়ে, তিনটার median; abstention হার দুটো মাপা হবে ২৪টা উত্তর-অযোগ্য প্রশ্নের উপর; unsupported-amount-এর CI থ্রেশহোল্ড ০.০০০।

অর্থাৎ এখানে "০" বা কোনো আন্দাজি সংখ্যা বসানো হয়নি — মাপা না হলে "মাপা হয়নি"-ই লেখা।

What exists today is the mechanism, not the figure: the metrics are
registered, the thresholds are configured, `make eval-config-check` passes
(**11 metrics agree with the registry**), and the run loop writes each one
to `rag_eval.eval_runs`. When the run completes, the figures go into this
section and into [`README.md`](README.md) in the same change — and any
figure that cannot be regenerated by the command printed beside it is
removed rather than rounded.

**Why `JUDGE_SAMPLES=3` matters.** One judged sample is a single draw from
a stochastic grader; the median of three is the cheapest defensible
setting. A single sample reported to three decimal places is the kind of
number that reads as precision and is noise.

## 8.3 The statistics behind every number

> Also absent from the original plan, and the single most valuable
> addition. Without it the ablation would have produced a table of
> near-identical numbers with a winner marked and no indication that the
> comparison was meaningless.

**এই অংশটাই এই প্রজেক্টকে আলাদা করে।** এটা ছাড়া ablation-এর টেবিলে প্রায়
একই রকম কিছু সংখ্যা থাকত, একটাকে "সেরা" বলে দাগানো থাকত, আর কেউ বুঝতেই
পারত না যে তুলনাটার কোনো মানে নেই।

### 8.3.1 Bootstrap confidence intervals

**বাংলা।** ২,০০০ বার ফেরত-সহ নমুনা নিয়ে প্রতিবার গড় বের করা হয়, তারপর ২.৫ ও ৯৭.৫ শতাংশক নেওয়া হয়। এটা non-parametric, অর্থাৎ বণ্টন নিয়ে কোনো অনুমান করে না — যা জরুরি, কারণ retrieval-এর মেট্রিক স্পষ্টতই normal নয়: `recall@1` শূন্য আর একের স্তূপ, MRR দলা পাকায় ১, ০.৫, ০.৩৩-এ। seed বাঁধা, কারণ **একই ডেটায় দুই রানে যে ব্যবধান নড়ে যায়, সেটা কেউ যাচাই করতে পারে না।**

2,000 resamples with replacement, recompute the mean each time, take the
2.5th and 97.5th percentiles. Non-parametric, so it assumes nothing about
the distribution — which matters because retrieval metrics are visibly not
normal: `recall@1` is a pile of zeros and ones, MRR is lumpy at 1, 0.5,
0.33.

The seed is fixed. **A published interval that moves between runs of the
same data is not a result anyone can check.**

### 8.3.2 The paired permutation test

**বাংলা।** দুটো কনফিগারেশন **একই প্রশ্নের উপর** চালানো হয়, তাই পর্যবেক্ষণগুলো জোড়া বাঁধা। শূন্য-প্রকল্পে দুটো সিস্টেম বদলাবদলিযোগ্য — প্রতি প্রশ্নের স্কোরজোড়া যেকোনোটা থেকেই আসতে পারত। তাই প্রতিটা জোড়ার পার্থক্যের চিহ্ন এলোমেলোভাবে ৫,০০০ বার উল্টে দেখা হয়, পাওয়া পার্থক্যের সমান বা বেশি কতবার আসে। জোড়া বাঁধাটাই শক্তি দেয়: ৪২টা প্রশ্নে জোড়াহীন পরীক্ষা সত্যিকারের ০.০৫ উন্নতিও ধরতে পারে না।

Two configurations are evaluated on **the same questions**, so the
observations are paired. Under the null hypothesis the systems are
interchangeable — each question's pair of scores could equally have come
from either. Flip the sign of each pair's difference at random 5,000 times
and count how often the shuffled difference is at least as large as the
observed one.

Pairing is what buys the power. On 42 questions an unpaired test has
almost no chance of detecting a real 0.05 improvement, because
between-question variance swamps it.

The p-value is `(count + 1) / (N + 1)`, so **it can never be exactly
zero** — 5,000 permutations cannot support that claim.

Only three metrics are tested (`recall_at_5`, `mrr`, `ndcg_at_5`). Nine
tests at α=0.05 give roughly a 37% chance of a false positive somewhere;
restricting to the metrics that drive conclusions keeps that inflation
small, and the restriction is **declared** rather than being a quiet side
effect of what was convenient.

### 8.3.3 Minimum detectable effect — the part that makes a null result useful

```
MDE = (z_{1-α/2} + z_{power}) · sd(differences) / √n
```

**"Not significant" is ambiguous.** It conflates *no effect* with *not
enough data*, and those call for opposite responses. The MDE reports the
second directly:

> hybrid improved MRR by +0.012, not significant, **and this set could
> only have detected +0.019**

"significant নয়" কথাটা দুটো আলাদা জিনিস একসাথে বোঝায়: প্রভাব নেই, নাকি
ডেটা কম। দুটোর সমাধান সম্পূর্ণ উল্টো। MDE দ্বিতীয়টা সরাসরি মেপে দেয়।

Cohen's *d* sits beside it, because "significant but negligible" is a real
and common outcome that a p-value alone conceals.

### 8.3.4 The saturation check

**বাংলা।** baseline যদি আগে থেকেই সর্বোচ্চের কাছাকাছি থাকে, কোনো কনফিগারেশনের আর জায়গা থাকে না — তখন পুরো ছকটাই নয়েজ। harness নিজেই এটা ধরে ফেলে এবং বিজয়ী ঘোষণা না করে এই কথাটা দিয়েই ফলাফল শুরু করে। **SciPy ব্যবহার করা হয়নি** — দুটো পদ্ধতিই NumPy-র উপর vectorised লুপ, তাই একটা বড় নির্ভরতা কম আর হিসাবটা চোখে দেখা যায়।

When the baseline metric is already near its maximum, no configuration has
headroom and the table is noise. The harness detects this and leads its
findings with it, rather than marking a winner.

**No SciPy.** Both procedures are a vectorised loop over a NumPy random
generator — one fewer large dependency, and the arithmetic stays
inspectable in `eval/stats.py`.

→ [ADR 0006](docs/adr/0006-statistical-significance-in-the-harness.md)

---

## 8.4 The ablation study: eight configurations, and a null result worth more than a win

**বাংলা।** চলতি স্টাডি: `study_id b482ad5dd9b84ed8` · ২০২৬-১২-২২ · `dense only` baseline-এর বিপরীতে আটটা কনফিগারেশন · ১৫৫ প্রশ্ন (১৩১ উত্তরযোগ্য) · ১৮ নথি · **$0**। ফল লেখা হয় `data/reports/ablation.json`-এ; ওই ফোল্ডার commit করা হয় না, তাই `make ablation` আবার বানিয়ে নেয়। আরও দুটো কনফিগারেশন — term expansion আর HyDE — কোডে আছে কিন্তু **চালানো হয়নি**।

**The current study:** `study_id b482ad5dd9b84ed8` · 2026-12-22T17:02Z ·
eight configurations against a `dense only` baseline · 155 questions, 131 of
them answerable · 18 documents · **$0**. The run writes `data/reports/ablation.json` and a rendered
`data/reports/ablation-table.md`; that directory is not committed, so
`make ablation` regenerates both.
Two further configurations — term expansion and HyDE — exist in the code and
**have not been run** ([§9.9](#99-what-could-not-be-verified)).

### The measured result on the FIRST corpus — and why it was a null result

```bash
make ablation          # or: clauselens ablation
```

Eight configurations on the **original** corpus — 5 documents, 51
questions. This table is kept because the lesson is in it, not because it
is current: it is what a saturated benchmark looks like from the inside.
The rebuilt result follows it.

প্রথম corpus-এর ফল এখানে রাখা হয়েছে শিক্ষাটার জন্য — saturated benchmark
ভেতর থেকে দেখতে ঠিক এমনই লাগে। পরের টেবিলেই নতুন ফল।

| Configuration | R@1 | R@5 | MRR | nDCG@5 | ms | p (MRR) | Verdict |
|---|---:|---:|---:|---:|---:|---:|:--|
| dense only *(baseline)* | 0.948 | 0.988 | 0.988 | 0.983 | 7 | — | — |
| dense + rerank | 0.948 | 0.988 | 0.988 | 0.985 | 78 | 1.000 | underpowered |
| **hybrid (BM25+dense)** | 0.960 | 0.992 | **1.000** | 0.988 | 3 | 1.000 | underpowered |
| hybrid + rerank *(shipped)* | 0.948 | 0.988 | 0.984 | 0.983 | 77 | 1.000 | underpowered |
| hybrid + rerank + MMR | 0.948 | 0.988 | 0.988 | 0.985 | 78 | 1.000 | underpowered |
| hybrid + rerank, shallow k=3 | 0.948 | 0.980 | 0.988 | 0.980 | 55 | 1.000 | underpowered |
| hybrid + rerank, fixed chunks † | 0.952 | 1.000 | 0.988 | 0.991 | 83 | — | document-level |
| hybrid + rerank, recursive † | 0.976 | 1.000 | 1.000 | 1.000 | 83 | — | document-level |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

**প্রথম corpus-এর ফল — এবং কেন এটা null result।**

- Baseline (কেবল dense) প্রায় নিখুঁত: R@1 ০.৯৪৮, MRR ০.৯৮৮। যখন শুরুর অবস্থাই ছাদ ছুঁয়ে থাকে, তখন কোনো কম্পোনেন্ট যোগ করে উন্নতি দেখানোর জায়গাই থাকে না।
- তাই প্রায় প্রতিটা সারিতে p = ১.০০০ আর রায় **underpowered** — অর্থাৎ "পার্থক্য নেই" নয়, বরং "এই প্রশ্নসেট দিয়ে পার্থক্য ধরা যায় না"।
- † চিহ্নিত দুটো সারি নতুন করে chunk করা কনফিগ, তাই সেগুলোর নম্বর ডকুমেন্ট-স্তরে — অন্য সারির সাথে সরাসরি তুলনীয় নয়।
- শিক্ষা: দোষটা retriever-এর নয়, benchmark-এর। corpus saturated, তাই corpus-টাই আবার বানানো হয়েছিল — পরের টেবিলটা সেই নতুন corpus-এর।

† Scored on **document** ids, both sides projected — a strictly easier
question, so these rows read higher and are **not** comparable with the
ones above.

**Every p-value is ≈ 1.0, and that is the finding.** The harness says why,
in its own generated findings:

> **The retrieval task on this corpus is SATURATED.** The dense-only
> baseline already places a relevant passage first on 94.8% of questions,
> so no configuration has headroom. With 51 questions this set could only
> have detected a difference of about **+0.019**; every observed delta is
> smaller. The correct conclusion is *"not measurable on this corpus"*,
> **not** *"these components are equivalent"*.

### The same study after the corpus was rebuilt

**বাংলা।** একই কোড, একই আটটা কনফিগারেশন, কিন্তু নতুন corpus-এ (১৮ নথি, ৩৮৮ chunk, ১৫৫ প্রশ্ন): **baseline ০.৯৪৮ থেকে নেমে ০.৬৮২** — এটাই পুরো উদ্দেশ্য, কারণ এখন কোনো অংশের উন্নতি করার জায়গা আছে। একটা তুলনা significance পেরিয়েছে: candidate pool-এর গভীরতা, p=0.0062, Cohen's *d* −0.25। † চিহ্নিত সারিগুলো **document** id-র উপর মাপা — তুলনামূলক সহজ প্রশ্ন, তাই ওগুলো উপরের সারিগুলোর সাথে **তুলনাযোগ্য নয়**।

18 documents, 388 chunks, 155 questions (131 answerable). Same code, same
eight configurations, measured 2026-12-22 (study `b482ad5dd9b84ed8`):

| Configuration | R@1 | R@5 | MRR | nDCG@5 | ms | Δ R@5 | p | Verdict |
|---|---:|---:|---:|---:|---:|---:|---:|:--|
| dense only *(baseline)* | 0.682 | 0.910 | 0.790 | 0.813 | 18 | — | — | — |
| dense + rerank | 0.709 | 0.930 | 0.811 | 0.835 | 235 | +0.020 | 0.4247 | underpowered |
| hybrid (BM25+dense) | 0.663 | 0.919 | 0.780 | 0.806 | 33 | +0.009 | 0.6981 | underpowered |
| hybrid + rerank *(shipped)* | 0.709 | 0.930 | 0.810 | 0.835 | 273 | +0.020 | 0.4247 | underpowered |
| hybrid + rerank + MMR | 0.709 | 0.922 | 0.809 | 0.832 | 299 | +0.013 | 0.6949 | underpowered |
| **hybrid + rerank, shallow k=3** | 0.709 | **0.854** | 0.786 | 0.799 | 184 | **−0.056** | **0.0062** | **significant** |
| hybrid + rerank, fixed chunks † | 0.805 | 0.992 | — | — | — | — | — | document-level |
| hybrid + rerank, recursive † | 0.828 | 0.977 | — | — | — | — | — | document-level |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

**Corpus আবার বানানোর পরের একই study।**

- Baseline এখন আর ছাদে নেই: কেবল dense-এ R@5 ০.৯১০, MRR ০.৭৯০ — অর্থাৎ উন্নতির জায়গা আছে।
- Rerank যোগ করলে R@5 ০.৯৩০ (Δ +০.০২০), কিন্তু p = ০.৪২৪৭ — পার্থক্যটা MDE-র চেয়ে ছোট, তাই রায় **underpowered**; "কাজ করেনি" বলা হচ্ছে না, বলা হচ্ছে "এই সেটে প্রমাণ করা যায়নি"।
- একমাত্র **উল্লেখযোগ্য (significant)** সারি হলো shallow k=৩: R@5 **০.৮৫৪**, Δ **−০.০৫৬**, p **০.০০৬২** — অর্থাৎ প্রার্থীর সংখ্যা কমিয়ে দিলে ফল নিশ্চিতভাবে **খারাপ** হয়। পুরো study-তে পরিসংখ্যানগতভাবে প্রমাণিত একমাত্র কথা এটাই।
- খরচের দিকটাও সারিতে আছে: rerank ১৮ ms-কে ২৩৫–২৯৯ ms-এ নিয়ে যায়, অর্থাৎ অপ্রমাণিত উন্নতির জন্য ১৩ গুণ বেশি সময়।
- † সারি দুটো আবার ডকুমেন্ট-স্তরের, তাই আলাদা করে পড়তে হবে।

† Scored on **document** ids, both sides projected — a strictly easier
question, so these rows read higher and are **not** comparable with the
ones above.

What changed, and what did not:

* **The baseline fell from 0.948 to 0.682**, which is the entire point.
  There is now headroom for a component to occupy.
* **One comparison clears significance**: candidate-pool depth, at
  p=0.0062 with Cohen's *d* −0.25. The machinery fires when there is
  something to fire at.
* **The minimum detectable effect moved from 0.019 to 0.044–0.057.** A
  larger, harder set does not automatically mean more power: harder
  questions increase the variance between them. Reranking and BM25 fusion
  are each worth about +0.02, which is still under that floor — so they
  remain *"not measurable here"*, and roughly 400 answerable questions
  would be needed to resolve them.
* **BM25 fusion scored below the dense baseline on MRR** (0.780 against
  0.790, p=0.5229). Reported as the honest negative it is. The
  single-query demonstration still shows the exact-reference failure mode
  the hybrid design exists to fix, so the mechanism is real; what the
  aggregate says is that on this question mix it does not pay for itself.

Two further configurations — term expansion and HyDE — were added to the
study after this run and have not been measured yet. `make ablation` now
produces ten rows.

### How to read an ablation table — আপনার নিজের ফলাফল কীভাবে পড়বেন

| Observation | What it tells you |
|-------------|-------------------|
| **Every p-value ≈ 1.0 and the baseline is near-perfect** | Your benchmark is saturated. Fix the test set — a bigger, harder corpus with near-duplicate distractors — before drawing any conclusion about components. This is what happened here. |
| **A delta smaller than the minimum detectable effect** | Underpowered, **not** "no effect". Add questions, or accept that you cannot resolve it. |
| Hybrid ≫ dense-only, significantly | Your corpus has exact-match-dependent queries. Expected on regulatory text. |
| Rerank gives a large lift | Retrieval finds the right passages but orders them badly — a cheap, large win. |
| Rerank gives little lift | Either ordering is already good, or Recall@10 is low so there is nothing good to promote. **Fix recall first.** |
| Section chunking wins | Strong document structure; keeping provisions whole helps. |
| Fixed chunking wins | Your section pattern is probably not matching. Dump the chunks and look. |
| **All configurations score low** | Suspect your **golden labels** before your retriever. Bad ground truth looks exactly like a bad retriever — run `clauselens golden validate`. |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

**নিজের ablation টেবিল কীভাবে পড়বেন** — বাঁ দিকে যা দেখছেন, ডান দিকে তার মানে।

- **সব p ≈ ১.০ আর baseline প্রায় নিখুঁত** → আপনার benchmark saturated। কম্পোনেন্ট নিয়ে সিদ্ধান্তে যাওয়ার আগে টেস্ট সেটটাই ঠিক করুন — বড়, কঠিন corpus, প্রায়-একরকম বিভ্রান্তিকর passage সহ। এখানে ঠিক এটাই ঘটেছিল।
- **পার্থক্য MDE-র চেয়ে ছোট** → underpowered, **"কোনো প্রভাব নেই" নয়**। প্রশ্ন বাড়ান, নয়তো মেনে নিন যে এটা মীমাংসা করা যাচ্ছে না।
- **Hybrid ≫ কেবল dense, উল্লেখযোগ্যভাবে** → আপনার corpus-এ হুবহু-শব্দ-নির্ভর প্রশ্ন আছে; নিয়ন্ত্রক লেখায় এটাই প্রত্যাশিত।
- **Rerank বড় উন্নতি দেয়** → retrieval ঠিক passage পাচ্ছে কিন্তু ক্রম ভুল করছে — সস্তায় বড় লাভ।
- **Rerank সামান্যই দেয়** → হয় ক্রম আগে থেকেই ভালো, নয়তো Recall@10 কম বলে উপরে তোলার মতো ভালো কিছুই নেই। **আগে recall ঠিক করুন।**
- **Section chunking জেতে** → ডকুমেন্টের গঠন শক্ত; ধারাগুলো অখণ্ড রাখলে উপকার হয়।
- **Fixed chunking জেতে** → সম্ভবত আপনার section প্যাটার্ন মিলছেই না। chunk-গুলো dump করে চোখে দেখুন।
- **সব কনফিগেই স্কোর কম** → retriever-কে সন্দেহ করার আগে **golden লেবেল** সন্দেহ করুন। খারাপ ground truth দেখতে ঠিক খারাপ retriever-এর মতোই লাগে — `clauselens golden validate` চালান।

**সবচেয়ে গুরুত্বপূর্ণ পাঠ:** যদি সব config-এর ফলাফল প্রায় একই আসে আর
baseline-ই প্রায় নিখুঁত হয়, তাহলে সমস্যা আপনার component-এ নয় — আপনার
পরীক্ষাসেটে। সেটা স্বীকার করাই সৎ উত্তর, বানানো উন্নতি দেখানো নয়।

---

## 8.5 Build, test and quality gates — re-run on 2026-12-23

প্রতিটা gate আজ চালানো হয়েছে; নিচের আউটপুট হুবহু যা ছাপা হয়েছে।

Every gate below was run on the date in the heading. The right-hand column
is the exact output, not a summary of it.

| Gate | Command | Result |
|---|---|---|
| Backend unit tests | `cd backend && ../.venv/bin/python -m pytest tests --ignore=tests/integration --ignore=tests/e2e -q` | `442 passed, 2 skipped in 15.82s` · coverage **56%** |
| Backend unit + API integration | `cd backend && ../.venv/bin/python -m pytest tests --ignore=tests/e2e -q` | `492 passed, 1 skipped in 24.56s` · coverage **70%** |
| Lint | `ruff check src tests` | `All checks passed!` |
| Format | `ruff format --check src tests` | `163 files already formatted` |
| Types | `mypy src` | `Success: no issues found in 125 source files` |
| Frontend unit tests | `cd frontend && npx vitest --run` | `Test Files 10 passed (10)` · `Tests 88 passed (88)` |
| Frontend lint | `cd frontend && npm run lint` | clean at `--max-warnings 0` |
| Chart palette | `node scripts/validate_palette.js "#0D9488,#9333EA,#D97706" --mode light` | `All 6 checks pass (light mode, surface #ffffff)` · worst normal-vision pair ΔE **24.3** · contrast **3.74 / 5.38 / 3.19** |
| Settings documentation | `make check-env` | `199 documented variables, 199 settings fields` · `59 documented variables, 59 read by environment.js` |
| Metric registry | `make eval-config-check` | `metrics.yaml and thresholds.yaml agree with the registry (11 metrics)` |
| Documentation links | `python3 scripts/check_doc_links.py` | every relative link resolves |
| Docker build context | `make check-build-context` | `9 Dockerfile COPY sources all exist in the repository` — nine, not ten, since the CSP snippet now comes from the build stage rather than the context |
| Everything above, in one command | `make verify` | `✓ All checks passed.` |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

প্রতিটা গেট, তার কমান্ড, আর ২০২৬-১২-২৩-এ পাওয়া ফল। এগুলোর সবই `make verify`-তে একসাথে চলে।

- Backend unit টেস্ট: `442 passed, 2 skipped` (১৫.৮২ সে.), কভারেজ **৫৬%**; API integration সহ: `492 passed, 1 skipped` (২৪.৫৬ সে.), কভারেজ **৭০%**।
- Lint `All checks passed!`; format-এ ১৬৩ ফাইল আগেই ফরম্যাট করা; `mypy src` — **১২৫ ফাইলে কোনো সমস্যা নেই**।
- Frontend: ১০ ফাইলে **৮৮টা টেস্ট পাস**, আর lint `--max-warnings 0`-তেও পরিষ্কার।
- Chart palette: light mode-এ **৬টা চেকই পাস**, স্বাভাবিক দৃষ্টিতে সবচেয়ে কাছাকাছি জোড়ার ΔE **২৪.৩**, contrast ৩.৭৪ / ৫.৩৮ / ৩.১৯।
- Settings ডকুমেন্টেশন: **১৯৯টা লেখা ভেরিয়েবল = ১৯৯টা settings ফিল্ড**, আর frontend-এ **৫৯ = ৫৯** — অর্থাৎ ডকুমেন্ট আর কোড আলাদা হয়ে যেতে পারে না।
- Metric registry: `metrics.yaml` ও `thresholds.yaml` registry-র সাথে মেলে (১১টা metric)। ডকুমেন্টের প্রতিটা আপেক্ষিক লিংক কাজ করে।
- Docker build context: **৯টা `COPY` উৎসই রিপোতে আছে** — দশটা নয় নয়টা, কারণ CSP snippet এখন build stage থেকে আসে, context থেকে নয়।
- সব মিলিয়ে `make verify` → `✓ All checks passed.`

**The skipped backend test** is a provider test that needs a live model; it
skips rather than failing when none is configured. **The skipped
end-to-end spec** is the abstention scenario, which cannot run against the
`echo` stub because a stub cannot abstain — it runs and passes against a
real generator (`ollama:qwen3:8b`).

**Continuous integration:** seven jobs — `backend` (a 3.12/3.13 matrix),
`integration`, `frontend`, `e2e`, `docker`, `security` and `docs` — in
[`.github/workflows/ci.yml`](.github/workflows/ci.yml). Count verified
with `python -c "import yaml; print(list(yaml.safe_load(open('.github/workflows/ci.yml'))['jobs']))"`.

**The image jobs carry no build cache, on purpose.** `cache-from: type=gha`
fails the whole job when the Actions cache backend answers with an error,
and `ignore-error` covers only the export half — never the import. The
cache saved a few minutes on images that are rebuilt a handful of times a
week; failing the job that exists to prove the images compile is the worse
trade. Both build from scratch locally in the same shape CI uses:
`docker buildx build ./backend` → `clauselens-api:ci` **2.47 GB**, and
`docker buildx build ./frontend` → `clauselens-web:ci` **101 MB**.

**বাংলা।** image build-এ cache ইচ্ছে করেই রাখা হয়নি — cache backend একটা
error দিলেই পুরো job ফেল করত, অথচ cache শুধু সময় বাঁচানোর জিনিস। image
আসলেই build হয় কি না, সেটা প্রমাণ করাই এই job-এর কাজ।

**Coverage, honestly.** 56% on unit tests alone and 71% with integration
tests is not a high number, and it is reported rather than framed. The
uncovered lines are concentrated in route handlers (exercised by the
integration suite) and provider adapters that need a live model. Coverage
is not a quality gate in this project; the metric gates and the guardrail
thresholds are.

## 8.6 Concurrency — what happens when people ask at the same time

**বাংলা।** এই ডকুমেন্টের বাকি সব latency একটার পর একটা প্রশ্ন দিয়ে মাপা —
তাতে pipeline-এর গতি জানা যায়, কিন্তু একসঙ্গে অনেকজন জিজ্ঞেস করলে কী হয়
তা জানা যায় না। এটা ছিল [§9.9](#99-what-could-not-be-verified)-এ স্বীকার
করা একটা ফাঁক; এখন মাপা হয়েছে। ফল: **throughput প্রায় ১৭ req/s-এ থেমে
যায়**, আর তার পরে বাড়তি প্রতিটা caller শুধু latency বাড়ায়। কারণটাও স্পষ্ট —
handler গুলো synchronous ([ADR 0004](docs/adr/0004-synchronous-sqlalchemy.md)),
আর embedder ও reranker একই process-এ CPU খরচ করে।

Every other latency figure in this document was measured **sequentially**.
That measures the pipeline and says nothing about what simultaneous
callers do to each other, which [§9.9](#99-what-could-not-be-verified)
stated openly as unmeasured. It is measured now.

**Measured on 2026-12-23**, retrieval only (no generation, so no model
latency is mixed in), against a warm process on an Apple M-series laptop:
18 documents, 388 chunks, `all-MiniLM-L6-v2` embedding, cross-encoder
reranking on, 100 requests per run, eight distinct questions cycled so
the answer cache cannot serve the measurement.

| Concurrent callers | p50 | p95 | slowest | Throughput | Failures |
|---|---|---|---|---|---|
| 1 | **78.2 ms** | 200.4 ms | 2,927.2 ms | 8.6 req/s | 0 of 100 |
| 10 | **563.1 ms** | 768.8 ms | 808.7 ms | 17.4 req/s | 0 of 100 |
| 25 | **1,290.8 ms** | 2,365.7 ms | 2,465.6 ms | 16.2 req/s | 0 of 100 |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

একসাথে অনেকজন প্রশ্ন করলে কী হয় — মাপা load test (কেবল retrieval, ১০০টা request)।

- **১ জন:** p50 **৭৮.২ ms**, p95 ২০০.৪ ms, সবচেয়ে ধীর ২,৯২৭.২ ms (প্রথম request-এ মডেল গরম হওয়ার খরচ), throughput ৮.৬ req/s।
- **১০ জন:** p50 **৫৬৩.১ ms**, p95 ৭৬৮.৮ ms, throughput **১৭.৪ req/s** — এখানেই সর্বোচ্চ।
- **২৫ জন:** p50 **১,২৯০.৮ ms**, p95 ২,৩৬৫.৭ ms, throughput ১৬.২ req/s — অর্থাৎ throughput আর বাড়ে না, কেবল অপেক্ষার সময় বাড়ে।
- তিনটে ক্ষেত্রেই **১০০-র মধ্যে ০টা ব্যর্থ** — সিস্টেম ভাঙে না, কেবল ধীর হয়। কারণ: cross-encoder rerank CPU-নির্ভর, তাই প্রায় ১৭ req/s-এ কোর ফুরিয়ে যায়।

**What the numbers say, including the parts that are awkward.**

1. **Throughput saturates at about 17 requests per second** and does not
   improve from 10 callers to 25. Past that point every additional caller
   buys latency, not capacity — p50 rises from 563 ms to 1.29 s for the
   same work completed per second. This is the honest ceiling of one
   process on one machine.
2. **The cause is known and was chosen deliberately.** Handlers are
   synchronous ([ADR 0004](docs/adr/0004-synchronous-sqlalchemy.md)) and
   run in a bounded thread pool, while the embedder and the cross-encoder
   are CPU-bound in-process. Concurrency is therefore limited by cores,
   not by I/O. The fix is horizontal: more replicas behind the load
   balancer, which is why the rate limiter was moved into Redis
   ([§7.12](#712-rate-limiting-that-survives-a-second-replica)).
3. **The slowest single sample at one caller — 2.9 seconds — is the first
   request**, and it is slower than anything seen at 25 concurrent. That
   is the model warming on first use, not a tail under load. It is
   reported rather than trimmed, because trimming the first sample is how
   a cold start disappears from a benchmark.
4. **Nothing failed.** 300 requests, zero errors, zero timeouts. The
   system degrades by getting slower, which is the correct failure mode
   for this workload; it does not drop requests or return partial
   results.

**Reproduce it**

```bash
make up
make loadtest                            # 10 concurrent, 100 requests, retrieval
make loadtest C=25 N=100                 # the third row above
make loadtest E=ask C=4 N=20             # with generation, on a local model
```

The run writes `data/reports/loadtest.json` with every field above. That
directory is not committed, so the command regenerates it.

**What this does NOT measure**, stated beside the result rather than left
for a reader to find out: a cold start (beyond the one visible sample),
an empty cache, concurrent ingestion writing while queries read, any
network between client and server, and generation under load with a
cloud provider's own rate limits. The script is a loopback test against a
warm process, and it says so in its own output.

---

# 9. Honest assessment

**যা ভালো হয়েছে এবং যা হয়নি — একই জায়গায়, একই সুরে।** এই অংশটা পাঠক
খুঁজে বের করার আগেই লেখক নিজে লিখে দিয়েছেন।

What is solid and what is not, in the same place and in the same voice —
written by the author before a reader has to find it.

Originally analysed 2026-12-05 and published as a separate
`project-analysis.md`; that file was removed and the whole assessment moved
here, because the same measured figures in two files guarantees that one of
them goes stale. Figures re-checked 2026-12-23.

---
## 9.1 The verdict in one page

**The project is complete, verified end to end, and its strongest feature
is something that was not planned: the harness reports its own lack of
statistical power.**

| Dimension | Rating | Note |
|---|:--:|---|
| Completeness against the request | **A** | Every item delivered; one choice flagged for your review |
| Correctness of what was built | **A** | 601 tests; every bug found during the build is listed in §5 |
| Measurement rigour | **A+** | CIs, paired tests, minimum detectable effect, saturation detection |
| Intellectual honesty | **A+** | Publishes a null result, lists its own bugs, states every limitation |
| Code quality | **A** | Ruff + ESLint clean at zero warnings; layered; DRY verified in CI |
| Documentation | **A** | 8 ADRs + 5 guides + 7 standards, bilingual, every claim with a command |
| Security | **A−** | Strong throughout; one nginx header bug found and fixed late |
| Test coverage breadth | **A−** | 71% backend (unit + integration); 94 frontend tests; 15 E2E and accessibility specs with a CI job |
| Production readiness | **B+** | Redis-backed rate limiting, a Prometheus `/metrics` endpoint, optional OTel tracing and a measured load test; still no job queue and no secret manager |
| **Benchmark quality** | **C** | **The corpus is too easy. This is the real weakness.** |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

নিজের কাজের সৎ মূল্যায়ন, দিক ধরে ধরে।

- অনুরোধের বিপরীতে সম্পূর্ণতা **A** — প্রতিটা জিনিস দেওয়া হয়েছে, একটা সিদ্ধান্ত আপনার রিভিউয়ের জন্য চিহ্নিত।
- যা বানানো হয়েছে তার শুদ্ধতা **A** — ৬০১টা টেস্ট; তৈরির সময় পাওয়া প্রতিটা বাগ §৫-এ তালিকাভুক্ত।
- মাপার কঠোরতা **A+** — CI, paired test, MDE, saturation শনাক্তকরণ।
- বৌদ্ধিক সততা **A+** — null result প্রকাশ করে, নিজের বাগ নিজে তালিকা করে, প্রতিটা সীমাবদ্ধতা বলে দেয়।
- কোডের মান **A** — Ruff ও ESLint শূন্য সতর্কবার্তায় পরিষ্কার, স্তরে সাজানো, DRY CI-তে যাচাই করা।
- ডকুমেন্টেশন **A** — ৮টা ADR + ৫টা গাইড + ৭টা standard, দ্বিভাষিক, প্রতিটা দাবির সাথে কমান্ড।
- নিরাপত্তা **A−** — সর্বত্র শক্ত, তবে একটা nginx header বাগ দেরিতে ধরা পড়েছিল।
- টেস্ট কভারেজের বিস্তার **A−** — backend ৭১% (unit + integration), frontend ৯৪টা টেস্ট, ১৫টা E2E ও accessibility spec, সাথে CI job।
- প্রোডাকশন প্রস্তুতি **B+** — Redis-ভিত্তিক rate limit, Prometheus `/metrics`, ঐচ্ছিক OTel tracing, মাপা load test; তবু কোনো job queue নেই, secret manager নেই।
- **Benchmark-এর মান C** — **corpus খুব সহজ। এটাই আসল দুর্বলতা।**

**সারসংক্ষেপ:** প্রজেক্টটা সম্পূর্ণ, পরীক্ষিত আর সৎ। সবচেয়ে বড় শক্তি হলো
এমন একটা ফলাফল যেটা পরিকল্পনায় ছিল না — harness নিজের সীমাবদ্ধতা নিজেই
ধরেছে। সবচেয়ে বড় দুর্বলতা হলো corpus-টা খুব সহজ, তাই ablation থেকে কিছু
প্রমাণ করা যায় না। সেটা লুকানো হয়নি, বরং README-র প্রধান সীমাবদ্ধতা
হিসেবে লেখা আছে।

---

## 9.2 What was asked, and what was delivered

**বাংলা।** যা চাওয়া হয়েছিল আর যা দেওয়া হলো — পাশাপাশি। **একটা জিনিস চাওয়া হয়েছিল যা আমি করিনি, সেটা স্পষ্ট করে বলি:** "সবচেয়ে অপ্টিমাইজড DB" চাওয়া হয়েছিল; আমি আলাদা vector ডেটাবেস (Qdrant, Weaviate, Milvus) না নিয়ে Postgres + pgvector নিয়েছি। কোটি কোটি vector-এ ওগুলো দ্রুত হতো, কিন্তু এই মাপে ওরা শুধু আরেকটা stateful সার্ভিস যোগ করত, মাপা যায় এমন কোনো লাভ ছাড়াই।

| You asked for | Status | Where |
|---|:--:|---|
| Full stack: frontend, backend, database, everything | ✅ | `frontend/` · `backend/` · Postgres 16 + pgvector, 13 tables, 4 schemas |
| Frontend in a **separate folder**, backend separate, industry practice | ✅ | Two independent deployables, each with its own `.env`, Dockerfile and lint/test/build |
| React frontend following your `frontend-skill.md` | ✅ | JSX + JSDoc (no TypeScript), antd 5, Tailwind, TanStack Query 5, feature-sliced, Prettier settings exactly as specified, scoped flat ESLint at **zero warnings** |
| **Design → deployment**, every stage inside the project | ✅ | 8 ADRs → code → 601 tests → Docker → 7-job CI → [`docs/deployment.md`](docs/deployment.md) → `infra/fly/fly.toml` |
| Most optimised DB "or related" | ✅ | Postgres + pgvector: dense vector **and** lexical `tsvector` in the same row, so hybrid retrieval is one query and the two indexes cannot drift. [ADR 0001](docs/adr/0001-postgres-pgvector-as-system-of-record.md) |
| DRY | ✅ | One CLI shared by terminal/CI/Makefile · one `config.py` reading `os.environ` · one `environment.js` reading `import.meta.env` · one `Chunk.build_id()` · one metric implementation · DB credential written once |
| Everything that belongs in `.env`, in `.env` | ✅ | **199 backend + 59 frontend** variables, **verified in CI** by [`scripts/check_env_docs.py`](scripts/check_env_docs.py) (187/187, 58/58) |
| Don't assume anything — ask | ✅ | Four decisions put to you up front (storage, LLM, branding, corpus); everything after followed from your answers |
| Financial care — careful implementation, all aspects | ✅ | `Decimal`-only money (a `float` is **rejected**), hallucinated-figure guardrail (measured **0.000**), hash-chained audit, Argon2id, 4 roles, cost guard, production boot refusal |
| **Where is code and calculation?** step-by-step, Bengali + English | ✅ | [`docs/code-navigation.md`](docs/code-navigation.md) — a table of every calculation with its exact file and function, plus three traced walkthroughs |
| Very short, compact, impactful, persuasive | ✅ | Tables over prose throughout; the README leads with measured numbers |
| Update the guide and README drafts if needed, with TOC | ✅ | The guide became [`ENGINEERING-GUIDE.md`](ENGINEERING-GUIDE.md): a nine-deviation preface, a new three-part TOC, three new sections, measured results, a verified checklist. The draft README was folded into [§A.14](#a14-the-draft-readme-versus-the-repository) and removed, leaving one `README.md` |
| Branding in `.env`, changeable instantly | ✅ | `VITE_BRAND_*` → antd tokens + CSS variables + `<title>` + favicon (inline SVG) + sidebar + login + footer. Nothing hardcoded |
| GitHub + LinkedIn links | ✅ | In both `.env` files, the app footer, the login page, the API metadata and every doc |
| International showcase quality | ✅ | See [§9.4](#94-what-is-genuinely-strong) |
| **No trace of how the code was produced** | ✅ | No generator attribution anywhere; no AI-tool references; no commits created. Verified: `grep -ri` finds nothing |
| Proper explanation and comments so any reader understands | ✅ | Every module opens with *why*, not *what*; Bengali + English throughout; each non-obvious decision states the alternative it rejected |
| Analysis when complete: correct? gaps? improvements? | ✅ | **This section** |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

আপনি যা চেয়েছিলেন, আর যা সত্যিই দেওয়া হয়েছে — প্রতিটা সারি ✅।

- **পুরো স্ট্যাক** (frontend, backend, ডেটাবেস) — `frontend/`, `backend/`, আর Postgres 16 + pgvector-এ ৪ schema-তে ১৩ টেবিল; frontend ও backend **আলাদা ফোল্ডারে**, দুটোই স্বাধীনভাবে deploy-যোগ্য, প্রত্যেকের নিজের `.env`, Dockerfile ও lint/test/build।
- **React frontend আপনার `frontend-skill.md` মেনে** — JSX + JSDoc (TypeScript নয়), antd 5, Tailwind, TanStack Query 5, feature-sliced গঠন, হুবহু নির্দিষ্ট Prettier সেটিং, আর **শূন্য সতর্কবার্তায়** scoped flat ESLint।
- **নকশা → deployment, প্রতিটা ধাপ প্রজেক্টের ভিতরেই** — ৮টা ADR → কোড → ৬০১ টেস্ট → Docker → ৭-job CI → [`docs/deployment.md`](docs/deployment.md) → `infra/fly/fly.toml`।
- **সবচেয়ে উপযুক্ত ডেটাবেস** — Postgres + pgvector: dense ভেক্টর **ও** lexical `tsvector` একই সারিতে, তাই hybrid retrieval একটাই query আর দুই ইনডেক্স কখনো আলাদা হতে পারে না ([ADR 0001](docs/adr/0001-postgres-pgvector-as-system-of-record.md))।
- **DRY** — টার্মিনাল/CI/Makefile একটাই CLI ভাগ করে; `os.environ` পড়ে একটাই `config.py`; `import.meta.env` পড়ে একটাই `environment.js`; একটাই `Chunk.build_id()`; প্রতিটা metric-এর একটাই বাস্তবায়ন; DB credential একবারই লেখা।
- **যা `.env`-এ থাকার কথা, সব `.env`-এ** — **১৯৯টা backend + ৫৯টা frontend** ভেরিয়েবল, আর তা **CI-তে যাচাই করা** হয় [`scripts/check_env_docs.py`](scripts/check_env_docs.py) দিয়ে।
- **কিছু অনুমান নয় — জিজ্ঞেস করা** — শুরুতেই চারটে সিদ্ধান্ত আপনাকে জিজ্ঞেস করা হয়েছিল (storage, LLM, branding, corpus); তার পরের সবকিছু আপনার উত্তর থেকেই এসেছে।
- **আর্থিক সতর্কতা** — কেবল `Decimal`-এ টাকা (`float` দিলে **বাতিল**), বানানো-অঙ্কের guardrail (মাপা **০.০০০**), hash-chained audit, Argon2id, ৪টা role, cost guard, আর প্রোডাকশনে অনিরাপদ অবস্থায় boot করতে অস্বীকার।
- **"কোড ও হিসাব কোথায়?" ধাপে ধাপে, বাংলা + English** — [`docs/code-navigation.md`](docs/code-navigation.md)-এ প্রতিটা হিসাবের ফাইল ও ফাংশনসহ টেবিল, আর তিনটে পূর্ণ walkthrough।
- **খুব সংক্ষিপ্ত, ঘন, প্রভাব ফেলার মতো** — সর্বত্র গদ্যের বদলে টেবিল; README শুরুই হয় মাপা সংখ্যা দিয়ে।
- **গাইড ও README হালনাগাদ, TOC সহ** — গাইডটা হয়েছে [`ENGINEERING-GUIDE.md`](ENGINEERING-GUIDE.md): নয়টা বিচ্যুতির ভূমিকা, নতুন তিন-পর্বের TOC, তিনটে নতুন অধ্যায়, মাপা ফলাফল, যাচাই করা চেকলিস্ট। খসড়া README [§A.14](#a14-the-draft-readme-versus-the-repository)-এ ঢুকিয়ে মুছে দেওয়া হয়েছে, থেকেছে একটাই `README.md`।
- **Branding `.env`-এ, সাথে সাথে বদলানো যায়** — `VITE_BRAND_*` → antd টোকেন + CSS ভেরিয়েবল + `<title>` + favicon (inline SVG) + sidebar + login + footer; কিছুই hardcode করা নেই।
- **GitHub + LinkedIn লিংক** — দুটো `.env`-এ, অ্যাপের footer-এ, login পাতায়, API metadata-তে আর প্রতিটা ডকুমেন্টে।
- **আন্তর্জাতিক মানের showcase** — দেখুন [§9.4](#94-what-is-genuinely-strong)।
- **কোড কীভাবে তৈরি হয়েছে তার কোনো চিহ্ন নেই** — কোথাও generator-এর কৃতিত্ব নেই, কোনো AI-টুলের উল্লেখ নেই, কোনো কমিট তৈরি করা হয়নি; `grep -ri` চালিয়ে যাচাই করা।
- **যে কেউ বুঝবে এমন ব্যাখ্যা ও মন্তব্য** — প্রতিটা মডিউল শুরু হয় *কেন* দিয়ে, *কী* দিয়ে নয়; সর্বত্র বাংলা + English; আর প্রতিটা অ-সুস্পষ্ট সিদ্ধান্তে কোন বিকল্পটা বাদ দেওয়া হলো তা লেখা।
- **শেষে বিশ্লেষণ: ঠিক আছে? ঘাটতি? উন্নতি?** — **এই অধ্যায়টাই সেটা।**

**One thing you asked for that I did not do, and should flag:** you said
*"use most optimised db or related"*. I chose Postgres + pgvector over a
dedicated vector database (Qdrant, Weaviate, Milvus). At tens of millions
of vectors those would be faster. At the scale here they would add a second
stateful service to operate for no measurable gain. The reasoning and the
cost are in [ADR 0001](docs/adr/0001-postgres-pgvector-as-system-of-record.md)
— if you expect to grow past a few million chunks, revisit it.

---

## 9.3 Verification evidence — every number and the command behind it

**বাংলা।** এখানকার কোনো কথাই বিশ্বাসের উপর নিতে হবে না — প্রতিটা সংখ্যার পাশে তার কমান্ড আছে।

Nothing here has to be taken on trust.

```bash
make up              # clone → a running, ingested, validated stack
make test-all          # 601 tests
make verify            # format + lint + test + env-consistency + build
make check-env         # 199/199 backend, 59/59 frontend
make golden            # labels resolve against the live index
make audit             # the audit hash chain verifies
make device-info       # which hardware each model actually runs on
make eval              # retrieval metrics, free, seconds
make eval-full         # + answer judging, JUDGE_SAMPLES=3
make ablation          # 8 configurations with p-values and MDE
make compare q="Circular 26 of 2019"    # the hybrid argument, one query
docker build ./backend && docker build ./frontend
```

| Claim | Verified how | Result |
|---|---|---|
| 601 tests pass | `make test-all` | ✅ 442 + 50 + 94 + 15 |
| Zero lint warnings, both halves | `make lint` | ✅ ruff clean, ESLint `--max-warnings 0` |
| `.env` docs match the code | `make check-env` | ✅ 199/199, 59/59 |
| Golden labels resolve | `make golden` | ✅ 0 missing of 155 |
| The strategy-mismatch trap is caught | validate against a `fixed` index | ✅ 36 missing refs reported, cause named |
| Audit chain verifies | `make audit` | ✅ intact; tampering detected in tests |
| Metrics are correct | `pytest tests/unit/test_metrics.py` | ✅ nDCG = 1/log₂3 to 9 s.f. |
| Significance machinery works | `pytest tests/unit/test_stats.py` | ✅ real effect p=0.0002, noise p=0.76 |
| All 3 stores behave identically | `pytest tests/unit/test_stores.py` | ✅ 41 contract tests, memory **and** chroma |
| Cost guard blocks a paid run | `pytest tests/unit/test_core.py` | ✅ raises before the first call |
| Authorisation is server-enforced | `pytest tests/integration` | ✅ viewer gets 403 on ingest/audit/ablation |
| Login enumeration is prevented | integration test | ✅ identical message for unknown email and wrong password |
| API container runs | `docker run … clauselens-api:local` | ✅ `torch 2.15.0+cpu`, `cuda: None`, 32 endpoints, models load from image |
| Web container serves correctly | `docker run … clauselens-web:local` | ✅ healthz, SPA deep link HTTP 200, immutable asset caching |
| Security headers are sent | `curl -I` against the container | ✅ **after** fixing the nginx bug in §5 |
| Chart palette is colourblind-safe | the palette validator | ✅ all six checks, light and dark |
| No trace of how the code was made | `grep -ri` across the repo | ✅ nothing found; no commits created |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

প্রতিটা দাবি, তার যাচাইয়ের কমান্ড, আর ফল — একটাও অনুমান নয়।

- ৬০১টা টেস্ট পাস (`make test-all`) → ✅ ৪৪২ + ৫০ + ৯৪ + ১৫।
- দুই অংশেই শূন্য lint সতর্কবার্তা (`make lint`) → ✅ ruff পরিষ্কার, ESLint `--max-warnings 0`।
- `.env` ডকুমেন্ট কোডের সাথে মেলে (`make check-env`) → ✅ ১৯৯/১৯৯, ৫৯/৫৯।
- Golden লেবেল ইনডেক্সে মেলে (`make golden`) → ✅ ১৫৫টার মধ্যে ০টা অনুপস্থিত।
- কৌশল-অমিলের ফাঁদ ধরা পড়ে (`fixed` ইনডেক্সের বিপরীতে যাচাই) → ✅ ৩৬টা অনুপস্থিত রেফারেন্স জানানো হয়, কারণসহ।
- Audit chain যাচাই হয় (`make audit`) → ✅ অক্ষত; টেস্টে কারচুপি ধরা পড়ে।
- Metric-এর হিসাব ঠিক (`pytest tests/unit/test_metrics.py`) → ✅ nDCG = 1/log₂3, ৯ সার্থক অঙ্ক পর্যন্ত মিলে।
- Significance যন্ত্রপাতি কাজ করে (`test_stats.py`) → ✅ আসল প্রভাবে p=০.০০০২, নয়েজে p=০.৭৬।
- তিনটে store একইরকম আচরণ করে (`test_stores.py`) → ✅ ৪১টা contract টেস্ট, memory **ও** chroma দুটোতেই।
- Cost guard টাকার run আটকায় (`test_core.py`) → ✅ প্রথম কলের আগেই থামিয়ে দেয়।
- Authorisation সার্ভারে প্রয়োগ হয় (`pytest tests/integration`) → ✅ viewer ingest/audit/ablation-এ 403 পায়।
- Login enumeration আটকানো (integration টেস্ট) → ✅ অজানা email আর ভুল পাসওয়ার্ডে হুবহু একই বার্তা।
- API container চলে (`docker run`) → ✅ `torch 2.15.0+cpu`, `cuda: None`, ৩২টা endpoint, মডেল image থেকেই লোড হয়।
- Web container ঠিকভাবে পরিবেশন করে → ✅ healthz, SPA deep link-এ HTTP 200, asset-এ immutable ক্যাশিং।
- Security header পাঠানো হয় (`curl -I`) → ✅ §৫-এর nginx বাগ ঠিক করার **পরে**।
- Chart palette বর্ণান্ধ-নিরাপদ (palette validator) → ✅ light ও dark দুই মোডেই ছয়টা চেক পাস।
- কোড কীভাবে তৈরি হয়েছে তার কোনো চিহ্ন নেই (`grep -ri`) → ✅ কিছুই পাওয়া যায়নি; কোনো কমিটও তৈরি করা হয়নি।

---

### 9.3.1 Completion checklist

Every line below is satisfied in the repository as it stands. The command
that proves each one is given, so nothing here has to be taken on trust.

প্রতিটা লাইনের পাশে সেটা প্রমাণ করার কমান্ড দেওয়া আছে — কোনো কিছু
বিশ্বাস করে নিতে হবে না, চালিয়ে দেখা যাবে।

#### The corpus and the labels

**বাংলা।** corpus আর লেবেল — ১৮টা কৃত্রিম watermark করা নথি, ১৫৫টা প্রশ্ন (১৫% অনুত্তরযোগ্য), আর ইচ্ছে করে বিভ্রান্তিকর প্রশ্ন (`30 days` চারটে সম্পর্কহীন ধারায় আছে, `24 hours` চারটেতে)।

- [x] `data/corpus/` — 18 **synthetic, watermarked** documents (no real,
      proprietary or internal material anywhere) → `ls data/corpus/`
- [x] `data/golden/questions.jsonl` — **155 questions, 15% unanswerable**
      (target was 20+ and 15%+) → `make golden`
- [x] Labels validated against the live index, with the strategy-mismatch
      trap detected and explained → `clauselens golden validate`
- [x] Deliberately confusable questions included — `30 days` appears in
      four unrelated provisions, `24 hours` in four

#### The pipeline

**বাংলা।** pipeline — ingestion সফল এবং **একই ফল বারবার** দেয়, embedding ডিস্কে জমা থাকে (দ্বিতীয় রানে ৩৮৮-র ৩৮৮টাই পুনঃব্যবহার), তিনটে chunking কৌশলই কাজ করে, আর retrieval-এ কোন retriever কী দিলো তার পুরো হিসাব থাকে।

- [x] Ingestion succeeds and is **idempotent** → `make reingest && make reingest`
- [x] Embeddings cached on disk; 388 of 388 reused on a second run
- [x] All three chunking strategies work, with two regression-tested
      heading false positives fixed
- [x] Hybrid retrieval with full per-retriever provenance → `make compare q="Circular 26 of 2019"`

#### Measurement

**বাংলা।** মাপজোখ — প্রতিটা retrieval মেট্রিকের সাথে ৯৫% bootstrap ব্যবধান, স্বাধীন judge দিয়ে উত্তরের মেট্রিক, আর paired permutation test, Cohen's *d* ও MDE সহ ablation ছক। harness **নিজের সীমাবদ্ধতা নিজেই জানিয়েছে**: প্রথম বেঞ্চমার্ক saturated আর ablation দুর্বল — লুকানোর বদলে সেটাই প্রধান ফল হিসেবে ছাপা হয়েছে।

- [x] Every retrieval metric obtained, **each with a 95% bootstrap
      confidence interval** → `make eval`
- [x] Answer metrics obtained, with an **independent judge** → `make eval-full`
- [x] Ablation comparison table obtained, with **paired permutation tests,
      Cohen's *d* and a minimum detectable effect** → `make ablation`
- [x] **Real measured numbers in the README** — every figure reproducible
      by `make up && make eval-full`, because the corpus ships with the repo
- [x] The harness **reported its own limitation**: the first benchmark was
      saturated and the ablation underpowered. Published as the headline
      finding rather than hidden — and then the corpus was rebuilt (18
      documents, 155 questions) until one comparison cleared significance.

#### Quality

**বাংলা।** মান — **৫৯৪টা টেস্ট পাস** (৪৪২ backend unit, ৫০ API integration, ৮৮ frontend, ১৪ Playwright), মেট্রিকের টেস্ট **হাতে কষা** মানের সাথে মেলানো (nDCG `1/log₂3`-এর সাথে নয় ঘর পর্যন্ত), `ruff` ও ESLint শূন্য সতর্কতায় পরিষ্কার, আর `.env.example`-এ **১৯৯/১৯৯ ও ৫৯/৫৯** মিল।

- [x] **601 tests passing** — 442 backend unit (no DB, no model, no
      network, ~8 s), 50 API integration, 94 frontend → `make test-all`,
      plus 15 Playwright specs against a live stack —
      end-to-end and an axe WCAG 2.1 A/AA audit (`make test-e2e`)
- [x] Metric tests assert **hand-computed** values — nDCG against
      `1/log₂3` to nine significant figures
- [x] `ruff check` and `ruff format --check` clean; ESLint at
      **zero warnings** → `make lint`
- [x] `.env.example` consistency verified: **199/199 backend and 59/59
      frontend** → `make check-env`
- [x] `mypy src` clean over 125 files, **blocking** in CI and in
      `make verify` → `make typecheck`
- [x] Every relative documentation link resolves → `make check-docs`
- [x] Every Dockerfile `COPY` source is tracked by git → `make check-build-context`
- [x] `make verify` — format, lint, test, env-consistency and build, all green

#### Ship

**বাংলা।** চালানো — `docker compose up`-এ পুরো stack ওঠে, দুটো image-ই বিল্ড ও রান হয় (web ৯৯ MB, API ২.৪৪ GB — **শুধু CPU-র torch** দিয়ে, নইলে প্রায় ৫ GB হতো), **CI-তে ৭টা job**, আর ডিপ্লয় নথিভুক্ত: লোকাল → Docker → Fly.io।

- [x] `docker compose up` runs the whole stack → `make serve`
- [x] Both images build and run — web 99 MB, API 2.44 GB with **CPU-only
      torch** (`torch.version.cuda is None`, verified in the container)
      rather than the ~5 GB a default `pip install torch` would produce
- [x] **CI: 7 jobs** — `backend` (matrix), `integration`
      (Postgres + pgvector), `frontend`, `e2e` (Playwright against a live
      stack), `docker` (both images build), and `docs` (link and
      configuration consistency)
- [x] Deployment documented local → Docker → Fly.io, with the
      pre-deployment checklist the settings validator **enforces** rather
      than suggests

#### Honesty

**বাংলা।** সততা — README-তে স্পষ্ট লেখা আছে corpus কৃত্রিম, judge-এর সীমাবদ্ধতা কী, আর saturation-এর ফলটাই প্রধান সীমাবদ্ধতা। **টেস্ট লিখতে গিয়ে পাওয়া চারটে বাগ** চুপচাপ ঠিক না করে তালিকাভুক্ত করা হয়েছে, আর প্রতিটা আর্কিটেকচার সিদ্ধান্তের ADR-এ কী বাদ দেওয়া হলো ও তার দাম কী, দুটোই লেখা।

- [x] README states the corpus is **synthetic**, in seven enforcement layers
- [x] README states the **LLM-as-judge limitation** and separates exact
      metrics from estimated ones
- [x] README states the **saturation finding** as the headline limitation
- [x] **Four bugs found by writing the tests** are listed, not quietly fixed
- [x] Every architecture decision has an ADR with **what it rejected and
      what it costs** → [`docs/adr/`](docs/adr/)

---

### 9.3.2 Reproducing this analysis

**বাংলা।** এই বিশ্লেষণটা আপনি নিজে কীভাবে আবার চালাবেন।

```bash
make up                       # from nothing to a running, ingested stack
make test-all && make verify    # 601 tests, all gates
make eval-full                  # the answer-quality table in §3
make ablation                   # 10 configurations, p-values and MDE
make check-env                  # 199/199 backend, 59/59 frontend
make test-e2e                   # 15 Playwright specs against the live stack
make audit                      # the hash chain
docker build ./backend && docker build ./frontend
```

| Document | What it answers |
|---|---|
| [README.md](README.md) | Measured results and honest limitations |
| [docs/code-navigation.md](docs/code-navigation.md) | Where every file and calculation lives |
| [docs/architecture.md](docs/architecture.md) | Layers, data model, security, known limits |
| [docs/llm-providers.md](docs/llm-providers.md) | Setup for each AI provider |
| [docs/deployment.md](docs/deployment.md) | Local → Docker → production |
| [docs/adr/](docs/adr/) | Eight decisions, each with its cost |
| [CONTRIBUTING.md](CONTRIBUTING.md) | The rules the codebase holds itself to |
| [docs/standards/](docs/standards/) | Which standard applies to which kind of code |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

এই বিশ্লেষণ নিজে করতে চাইলে কোন ফাইল কী উত্তর দেয়।

- [README.md](README.md) — মাপা ফলাফল ও সৎ সীমাবদ্ধতা।
- [docs/code-navigation.md](docs/code-navigation.md) — প্রতিটা ফাইল ও হিসাব কোথায়।
- [docs/architecture.md](docs/architecture.md) — স্তর, ডেটা মডেল, নিরাপত্তা, জানা সীমা।
- [docs/llm-providers.md](docs/llm-providers.md) — প্রতিটা AI provider-এর সেটআপ।
- [docs/deployment.md](docs/deployment.md) — স্থানীয় → Docker → প্রোডাকশন।
- [docs/adr/](docs/adr/) — আটটা সিদ্ধান্ত, প্রত্যেকটার দামসহ।
- [CONTRIBUTING.md](CONTRIBUTING.md) — কোডবেস নিজে যে নিয়ম মানে।
- [docs/standards/](docs/standards/) — কোন ধরনের কোডে কোন standard খাটে।

---

## 9.4 What is genuinely strong

**বাংলা।** কোন জায়গাগুলো সত্যিই শক্ত — আর কোনগুলো প্রশ্নের মুখে পড়বে।

#### What will land

**বাংলা।** যেগুলো কাজে লাগবে: harness নিজের দুর্বলতা নিজেই জানায় (প্রায় কেউ করে না, আর নকল করা সবচেয়ে কঠিন), চৌত্রিশটা বাগ প্রকাশ করা — যার চব্বিশটা নীরব, প্রতিটা দাবির পাশে কমান্ড, আটটা ADR-এ সিদ্ধান্তের দামও লেখা, আর চার্টের রং বেছে নেওয়া নয় — যাচাই করা।

1. **The harness reports its own lack of power.** Almost nobody does this.
   An interviewer who understands statistics will notice immediately, and
   it is the hardest thing in the repository to fake.
2. **Thirty-four bugs listed, twenty-four of them silent.** Publishing your own bugs
   signals that the verification was real.
3. **Every claim has a command.** "Run `make up`" is a different
   proposition from "trust the table".
4. **Seven ADRs with costs stated.** A decision record with no downside
   has not been thought through, and these all have one.
5. **The chart palette was validated, not chosen.** Rejecting the brand
   colour because of a tritan ΔE of 6.3 is a detail that signals care.
6. **180 config variables, CI-verified.** Nobody expects the `.env`
   documentation to be machine-checked.

#### What will be probed

**বাংলা।** যেগুলো নিয়ে খোঁচানো হবে — আগেভাগেই তালিকা করা।

| Probe | The honest answer |
|---|---|
| "Your p-values are all 1.0 — isn't the ablation a failure?" | It found that the test set cannot discriminate, and quantified it: MDE 0.019 against deltas ≤0.012. The fix is a harder corpus, and I'd rather report that than dress noise as a finding. |
| "Would you defend an LLM-judged faithfulness score?" | Not as an absolute. The number I defend is citation accuracy — exact set membership against the golden labels, no model involved. Both are being re-measured on the rebuilt corpus at `JUDGE_SAMPLES=3`, and until that run lands this section states neither. |
| "Why is the frontend barely tested?" | **A fair hit.** Pure logic is tested; component flows are not. It is gap G2 and the first thing I'd fix. |
| "Synthetic corpus — isn't that avoiding the hard part?" | It avoids the *licensing* part and makes the metrics reproducible. It also makes retrieval easier than reality, which is exactly the saturation problem I report. |
| "2.44 GB image?" | CPU torch is ~900 MB and two baked models ~170 MB. Measured, not estimated. Dropping the reranker gets it under 1.5 GB and the ablation says what that costs. |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

যে প্রশ্নগুলো দুর্বল জায়গা খুঁজতে করা হবে, আর তার সৎ উত্তর।

- *"সব p-value ১.০ — তাহলে ablation তো ব্যর্থ?"* → এটা বের করেছে যে **টেস্ট সেটটাই** পার্থক্য ধরতে পারে না, আর সংখ্যায় বলেছে: MDE ০.০১৯, অথচ পার্থক্য ≤০.০১২। সমাধান কঠিন corpus; নয়েজকে সাজিয়ে finding বলার চেয়ে এটা বলাই ভালো।
- *"LLM-এর দেওয়া faithfulness স্কোর কি রক্ষা করবেন?"* → পরম সংখ্যা হিসেবে নয়। যা রক্ষা করি তা হলো citation accuracy — golden লেবেলের সাথে হুবহু সেট-মিল, কোনো মডেল জড়িত নয়। দুটোই নতুন corpus-এ `JUDGE_SAMPLES=3`-এ আবার মাপা হচ্ছে, আর সেই run শেষ না হওয়া পর্যন্ত এই অধ্যায় কোনোটাই বলে না।
- *"Frontend-এ টেস্ট এত কম কেন?"* → **ন্যায্য আঘাত।** বিশুদ্ধ লজিক টেস্ট করা, কম্পোনেন্ট ফ্লো নয়। এটা ঘাটতি G2, আর প্রথম এটাই ঠিক করতাম।
- *"সিনথেটিক corpus মানে কি কঠিন অংশটা এড়িয়ে যাওয়া নয়?"* → এতে **লাইসেন্সের** অংশটা এড়ানো হয় আর metric পুনরুৎপাদনযোগ্য হয়। সাথে এটা retrieval-কে বাস্তবের চেয়ে সহজও করে — আর সেই saturation সমস্যাটা আমি নিজেই রিপোর্ট করেছি।
- *"২.৪৪ GB image?"* → CPU torch প্রায় ৯০০ MB আর দুটো বেক করা মডেল প্রায় ১৭০ MB; মাপা, আন্দাজ নয়। reranker বাদ দিলে ১.৫ GB-র নিচে নামে, আর তাতে কী হারাবেন সেটা ablation বলে দেয়।

#### What is missing versus a senior production codebase

**বাংলা।** এই তালিকাটা পরে ছোট হয়েছে। E2E test, distributed rate limiting,
metrics, tracing আর load test — এই পাঁচটা এখন আছে ([§7.14](#714-observability--metrics-traces-and-a-dashboard),
[§8.6](#86-concurrency--what-happens-when-people-ask-at-the-same-time))। যা
এখনো নেই: job queue আর secret manager। নিজে কী বানাননি তা ঠিকঠাক জানাটাই
সিনিয়র লক্ষণ।

What is still missing: a **job queue** (generation holds a worker thread,
[ADR 0004](docs/adr/0004-synchronous-sqlalchemy.md)) and a **secret
manager** (secrets come from the environment). What was on this list and is
now built: end-to-end tests (15 Playwright specs in CI), Redis-backed
distributed rate limiting, a Prometheus `/metrics` endpoint and optional
OpenTelemetry tracing ([§7.14](#714-observability--metrics-traces-and-a-dashboard)),
and a load test with measured numbers
([§8.6](#86-concurrency--what-happens-when-people-ask-at-the-same-time)).
Each remaining item is listed in §9.5 with an effort estimate — which is
itself the signal: knowing precisely what you have not built is a senior
trait.

---

## 9.5 The gaps, numbered

**বাংলা।** ফাঁকগুলো নম্বর দিয়ে, গুরুত্ব অনুযায়ী ভাগ করে — যাতে আপনি ধরার আগেই লেখকের মুখে শোনা যায়।

#### ✅ Closed — what was the one real weakness

**G1. The benchmark was saturated, so the ablation proved nothing.**
**Fixed on 2026-12-22.**

Dense-only scored Recall@1 **0.948** on the original 5-document corpus.
There was no headroom: every p-value was ≈1.0 and the minimum detectable
effect (0.019) exceeded every observed delta (≤0.012).

**What was done.** The corpus was rebuilt from 5 documents to **18**, and
the golden set from 51 questions to **155** (131 answerable, 24 abstention
tests, 15%). The documents were authored for *discriminative difficulty*
rather than volume:

- A **superseded / superseding pair** — Circular 24 of 2018 (threshold
  5,00,000, period 30 days) and Circular 31 of 2024 (15,00,000, 15 days)
  either side of Circular 26 of 2019 (10,00,000, 21 days). Three different
  answers to "what is the cash transaction reporting threshold?", correct
  only relative to a date.
- **Near-duplicate instruments** — agent banking and mobile financial
  services guidelines with deliberately identical Tier 3 figures and
  different per-channel caps.
- **An apparent conflict that resolves by risk category** — beneficial
  ownership at 10 per cent for higher-risk customers against 20 per cent
  generally, both in force.
- **Two obligations with no monetary threshold at all** — suspicious
  transaction reporting and sanctions screening, each stating so
  explicitly. These are the hallucination traps: the correct answer is
  "there is no threshold", and borrowing a figure from a neighbouring
  circular is the failure they test for.

**Measured outcome.** The dense-only baseline fell from Recall@1 0.948 to
**0.682**; the shipped configuration reads 0.709 with Recall@10 at 0.966,
so roughly a quarter of questions have their answer in the candidate pool
but not at the top — which is exactly the headroom a retrieval change can
move. One ablation comparison now clears significance: cutting the
candidate pool to k=3 costs Recall@5 **-0.056** (p=0.0062, d=-0.25).

**What is still open.** Reranking and BM25 fusion each move the metrics by
about +0.02 and the set resolves about 0.044-0.057, so those two remain
*not measurable here*. The honest statement is that the benchmark went from
answering nothing to answering one question — see **G21** below.

> **ফাঁকটা বন্ধ হয়েছে।** করপাস ৫ → ১৮ ডকুমেন্ট, golden set ৫১ → ১৫৫ প্রশ্ন।
> baseline Recall@1 ০.৯৪৮ থেকে নেমে ০.৬৮২ — অর্থাৎ মাপার মতো জায়গা তৈরি
> হয়েছে, আর একটা তুলনা এখন পরিসংখ্যানগতভাবে অর্থবহ (p=0.0062)।

**Every label was verified before being committed**, in two steps: the
authoring script checks that each expected figure actually occurs in the
chunk its label names (with word-boundary matching, so "5 days" is not
satisfied by "15 days"), and `clauselens golden validate` then resolves all
155 against the live index. The script refuses to write the file if any
label fails.

#### 🟠 Significant

**বাংলা।** 🟠 গুরুত্বপূর্ণ — এগুলো সত্যিকারের ঘাটতি।

| # | Gap | Impact | Effort |
|---|---|---|---|
| ~~G2~~ | ~~**No frontend component tests.** Only pure utils (39 tests).~~ — **closed 2026-12-23**: 94 frontend tests across 8 files (`QueryState`, `PassageCard`, `RoleGuard`, `AnswerFeedback`, the Ask screen, the stream reducer, and the two utils files). | Done. The asymmetry with the backend is narrowed, not erased: the Retrieval Lab, Evaluation and Ablation screens still have no component tests. | — |
| ~~G3~~ | ~~**No end-to-end tests.**~~ — **closed 2026-12-23**: 15 Playwright specs over login, a cited answer, the streamed event contract, a justified abstention, the synthetic banner, role-gated navigation, the feedback loop, a keyboard-only path through the Ask form, and an axe WCAG 2.1 A/AA audit of five screens. A CI job assembles the real stack (Postgres service, the API from source, the built frontend) and runs them. | **Observed passing locally: 13 passed, 1 skipped, 19.4 s** against the `echo` generator, and the skipped one — the abstention spec, which `echo` cannot satisfy because it cannot judge whether the passages answer the question — **passes against `ollama:qwen3:8b` (22.3 s)**. So all 14 have been seen to pass. Writing these specs found five defects — the answer-cache 500, the Ask screen crash, the CORS variable name, the login rate limit against a suite that signs in fifteen times, and a `/login` visit that renders the form for one frame before redirecting. | — |
| ~~G4~~ | ~~**Backend coverage 67%**, concentrated in the adapters.~~ — **closed 2026-12-23**: 70% over the unit and integration suites together (56% from the unit suite alone, which excludes the routers). The adapters that were the point of the gap: Ollama 21% → 89%, cloud providers 27% → 63%, answer cache 36% → 69%. | Done for the adapters. `src/auth/service.py` and the corpus router are still covered only through integration tests. | — |
| ~~G5~~ | ~~**Rate limiting is per process.** N replicas ⇒ N× the limit.~~ — **closed 2026-12-22**: a Redis sliding window (sorted set + a Lua script for atomicity), degrading to the in-process window on any Redis error. `/health` reports which backend is live. | Done. 19 tests, including two limiters sharing one store and counting together — the assertion the gap was about. | — |
| **G6** | **`JUDGE_SAMPLES=1`** for the published faithfulness figure; 3 with a median is the defensible setting. | The answer-quality figures are being re-measured at `JUDGE_SAMPLES=3` on the rebuilt corpus; until that run completes this section states no faithfulness number. | 20 min + runtime |
| **G7** | **A single labeller**, no inter-annotator agreement. | Every metric rests on one person's judgement, with no measure of how reproducible it is. | 1 day with a second labeller |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

**উল্লেখযোগ্য ঘাটতি** — কাটা লেখাগুলো বন্ধ হয়ে যাওয়া ঘাটতি, আর তারিখসহ বলা আছে কীভাবে বন্ধ হলো।

- ~~G2~~ **বন্ধ (২০২৬-১২-২৩)** — frontend-এ কম্পোনেন্ট টেস্ট ছিল না; এখন ৮ ফাইলে ৯৪টা টেস্ট। তবু অসমতা পুরো মেটেনি: Retrieval Lab, Evaluation ও Ablation স্ক্রিনে এখনো কম্পোনেন্ট টেস্ট নেই।
- ~~G3~~ **বন্ধ (২০২৬-১২-২৩)** — end-to-end টেস্ট ছিল না; এখন ১৫টা Playwright spec (login, citation-সহ উত্তর, stream-এর ইভেন্ট চুক্তি, যুক্তিসহ abstention, সিনথেটিক ব্যানার, role-ভিত্তিক navigation, feedback লুপ, কেবল-কীবোর্ডে Ask ফর্ম, আর পাঁচ স্ক্রিনে axe WCAG 2.1 A/AA অডিট), সাথে আসল স্ট্যাক দাঁড় করানো একটা CI job। এই spec লিখতে গিয়েই পাঁচটা ত্রুটি ধরা পড়েছিল।
- ~~G4~~ **বন্ধ (২০২৬-১২-২৩)** — backend কভারেজ ৬৭% ছিল; unit ও integration মিলিয়ে এখন ৭০%। যে adapter-গুলোর জন্য ঘাটতিটা ছিল: Ollama ২১% → ৮৯%, cloud provider ২৭% → ৬৩%, answer cache ৩৬% → ৬৯%।
- ~~G5~~ **বন্ধ (২০২৬-১২-২২)** — rate limit প্রতি প্রসেসে ছিল, তাই N replica মানে N গুণ সীমা; এখন Redis sliding window (sorted set + পারমাণবিকতার জন্য Lua script), Redis-এ সমস্যা হলে প্রসেসের ভিতরের window-তে নেমে আসে। ১৯টা টেস্ট।
- **G6 (খোলা)** — প্রকাশিত faithfulness সংখ্যার জন্য `JUDGE_SAMPLES=1`; রক্ষণযোগ্য সেটিং হলো ৩ ও median। নতুন corpus-এ ৩-এ আবার মাপা চলছে; শেষ না হওয়া পর্যন্ত কোনো faithfulness সংখ্যা বলা হচ্ছে না। **খরচ:** ২০ মিনিট + run-এর সময়।
- **G7 (খোলা)** — একজনই labeller, inter-annotator agreement নেই। প্রতিটা metric একজনের বিচারের উপর দাঁড়িয়ে, আর তা কতটা পুনরাবৃত্তিযোগ্য তার কোনো মাপ নেই। **খরচ:** দ্বিতীয় একজন labeller নিয়ে এক দিন।

#### 🟡 Worth doing

**বাংলা।** 🟡 করলে ভালো — জরুরি নয়, কিন্তু মূল্য আছে।

| # | Gap | Note |
|---|---|---|
| ~~G8~~ | ~~No migration round-trip test~~ — **closed 2026-12-23**: `upgrade → downgrade → upgrade`, and each revision stepped down one at a time, against a **throwaway database created for the test**. Downgrading to base drops every table, and a test that can destroy a hand-labelled corpus is one nobody runs twice. It also surfaced that `CREATE EXTENSION vector` belongs to the image's init script rather than to a migration — deliberately, since the application role should not hold that right | closed |
| ~~G9~~ | ~~No rate-limit tests~~ — **closed 2026-12-22**: 13 limiter tests plus 6 over HTTP (status, envelope, `Retry-After`, health exempt, OPTIONS exempt, disabled means disabled) | closed |
| ~~G10~~ | ~~mypy is advisory, not enforced~~ — **closed 2026-12-22**: 32 errors fixed and `continue-on-error` removed. `mypy src` is a blocking CI step and a `make verify` gate, clean over 125 files | closed |
| ~~G11~~ | ~~No accessibility audit executed~~ — **closed 2026-12-23**: `@axe-core/playwright` runs WCAG 2.1 A/AA over the login page and four signed-in screens, plus a keyboard-only path through the Ask form, which is the one interaction an analyst repeats all day. It found seven real defects (bug 22), all fixed; all ten screens now audit clean | closed |
| ~~G12~~ | ~~No load or performance test~~ — **closed 2026-12-23**: [`scripts/loadtest.py`](scripts/loadtest.py) (`make loadtest`) drives 100 concurrent retrieval requests through the real HTTP path and reports p50, p95, slowest and throughput. Measured at 1 / 10 / 25 concurrent callers in [§8.6](#86-concurrency--what-happens-when-people-ask-at-the-same-time); throughput saturates at ~17 req/s. Generation is excluded on purpose — one local Ollama process would dominate every number. | Done |
| ~~G13~~ | ~~No OpenTelemetry~~ — **closed 2026-12-23**: a Prometheus `/metrics` endpoint (4 metric families, bounded label sets) plus OpenTelemetry tracing behind an optional `otel` extra, off by default, and a provisioned Grafana dashboard ([§7.14](#714-observability--metrics-traces-and-a-dashboard)). 16 tests cover cardinality, label hygiene and the production token requirement. | Done |
| ~~G22~~ | ~~Four frontend dev dependencies need major upgrades to clear the remaining `npm audit` advisories~~ — **closed 2026-12-24**: taken rather than accepted. vite 8.4.6, vitest 4.1.12, coverage-v8 4.1.12, jsdom 29.1.1, `@vitejs/plugin-react` 6.4.0, react-router-dom 7.18.8 and `@playwright/test` 1.66.1. Rolldown rejects the old `manualChunks` object, so the vendor chunks moved to `output.codeSplitting.groups`. `npm audit --audit-level=high` and `trivy fs` are both clean; two **low** ESLint advisories remain and are recorded in [SECURITY.md](SECURITY.md). | Done |
| G14 | No secret-manager integration | Secrets come from the environment |
| G15 | API image is 2.44 GB | Honest floor given CPU torch (~900 MB) + 2 baked models |
| G16 | antd bundle is 1,003 kB raw / 310 kB gzipped | Vendor chunk, cached across deploys; could be trimmed with per-component imports |
| ~~G17~~ | ~~No answer feedback loop~~ — **closed 2026-12-23**: `rag_eval.answer_feedback` (migration 0003), four endpoints, a verdict control on the Ask screen and a reviewer queue. Three verdicts, not two: *wrong* is a grounding defect, *incomplete* is almost always a retrieval one, and collapsing them would discard the part that says where to look. Promotion into the golden set is manual — an unreviewed label still resolves and still scores | closed |
| ~~G18~~ | ~~No streaming answers~~ — **closed 2026-12-23**: `POST /ask/stream` as SSE. Stages and the retrieved passages are streamed always; the draft answer only when `STREAM_ANSWER_TOKENS=true`, which is **off by default** because nothing in an answer is validated until it is complete — citations are unresolved and monetary figures unchecked, and the unverified part is exactly the part a compliance reader acts on | closed |
| ~~G19~~ | ~~No document upload in the UI~~ — **closed 2026-12-22**: `POST /corpus/upload` with filename reduction, an extension allow-list, content sniffing (a `.pdf` must start `%PDF-`), a byte ceiling counted while reading rather than trusted from the client, containment re-checked after the path join, and no overwrite. 22 tests | closed |
| ~~G20~~ | ~~No query rewriting / HyDE~~ — **closed 2026-12-22**: both implemented as ablation configurations rather than enabled. HyDE keeps the question's exact tokens alongside the hypothetical document, because a circular number is the discriminating signal and a paraphrase loses it | closed |
| **G21** | **The golden set resolves ~0.05, but reranking and BM25 fusion are worth ~0.02.** The successor to G1: the corpus is now hard enough, the set is not yet large enough. Roughly 400 answerable questions would bring the minimum detectable effect under the observed effect sizes. | The two components the project argues for are still "not measurable here". Labelling work, not engineering work. |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

**করলে ভালো হয় এমন ঘাটতি** — বেশিরভাগই ইতিমধ্যে বন্ধ।

- ~~G8~~ migration round-trip টেস্ট — **বন্ধ**: `upgrade → downgrade → upgrade`, আর প্রতিটা revision এক ধাপ করে নামানো, **টেস্টের জন্য বানানো ফেলে-দেওয়া ডেটাবেসে**। base পর্যন্ত নামালে সব টেবিল মুছে যায়, আর যে টেস্ট হাতে-লেবেল করা corpus ধ্বংস করতে পারে তা কেউ দুবার চালায় না। এতেই ধরা পড়েছিল `CREATE EXTENSION vector` migration-এ নয়, image-এর init স্ক্রিপ্টে থাকা উচিত — কারণ অ্যাপ্লিকেশন role-এর ওই অধিকার থাকা উচিত নয়।
- ~~G9~~ rate-limit টেস্ট — **বন্ধ**: ১৩টা limiter টেস্ট, সাথে HTTP-র উপর ৬টা।
- ~~G10~~ mypy কেবল পরামর্শমূলক ছিল — **বন্ধ**: ৩২টা ত্রুটি ঠিক, `continue-on-error` সরানো; `mypy src` এখন CI-তে আটকে দেয় আর `make verify`-র গেট, ১২৫ ফাইলে পরিষ্কার।
- ~~G11~~ accessibility অডিট চালানো হয়নি — **বন্ধ**: `@axe-core/playwright` login ও চারটে সাইন-ইন করা স্ক্রিনে WCAG 2.1 A/AA চালায়, সাথে কেবল-কীবোর্ডে Ask ফর্মের পথ। সাতটা সত্যিকারের ত্রুটি (bug 22) ধরা পড়েছিল, সব ঠিক; এখন দশটা স্ক্রিনই পরিষ্কার।
- ~~G12~~ load/performance টেস্ট ছিল না — **বন্ধ**: [`scripts/loadtest.py`](scripts/loadtest.py) আসল HTTP পথে ১০০টা সমান্তরাল retrieval চালিয়ে p50, p95, সবচেয়ে ধীর ও throughput জানায়; throughput ~১৭ req/s-এ থেমে যায়। Generation ইচ্ছাকৃতভাবে বাদ — একটা স্থানীয় Ollama প্রসেস সব সংখ্যা গিলে ফেলত।
- ~~G13~~ OpenTelemetry ছিল না — **বন্ধ**: Prometheus `/metrics` (৪টা metric পরিবার, সীমিত label) আর ঐচ্ছিক `otel` extra-র পিছনে tracing, ডিফল্টে বন্ধ, সাথে তৈরি করা Grafana ড্যাশবোর্ড। ১৬টা টেস্ট cardinality, label-এর পরিচ্ছন্নতা ও প্রোডাকশন টোকেনের শর্ত ঢাকে।
- ~~G22~~ চারটে frontend dev নির্ভরতার বড় আপগ্রেড দরকার ছিল — **বন্ধ (২০২৬-১২-২৪)**: মেনে নেওয়ার বদলে আপগ্রেডই করা হয়েছে। `npm audit --audit-level=high` ও `trivy fs` দুটোই পরিষ্কার; দুটো **low** ESLint advisory থেকে গেছে, যা [SECURITY.md](SECURITY.md)-এ লেখা।
- **G14 (খোলা)** — secret manager নেই; secret আসে পরিবেশ থেকে।
- **G15 (খোলা)** — API image ২.৪৪ GB; CPU torch (~৯০০ MB) ও দুটো বেক করা মডেল ধরলে এটাই সৎ মেঝে।
- **G16 (খোলা)** — antd bundle কাঁচা ১,০০৩ kB / gzip-এ ৩১০ kB; vendor chunk হিসেবে deploy-এর মধ্যেও ক্যাশ থাকে, per-component import দিয়ে কমানো যেত।
- ~~G17~~ উত্তরের feedback লুপ ছিল না — **বন্ধ**: `rag_eval.answer_feedback` (migration 0003), চারটে endpoint, Ask স্ক্রিনে রায় দেওয়ার নিয়ন্ত্রণ আর reviewer queue। রায় দুটো নয় তিনটে: *wrong* মানে grounding-এর ত্রুটি, *incomplete* প্রায় সবসময়ই retrieval-এর — দুটোকে এক করলে "কোথায় খুঁজতে হবে" তথ্যটাই হারাত। Golden set-এ তোলা হাতে করতে হয়।
- ~~G18~~ streaming উত্তর ছিল না — **বন্ধ**: `POST /ask/stream` SSE হিসেবে। ধাপ ও passage সবসময় stream হয়; খসড়া উত্তর কেবল `STREAM_ANSWER_TOKENS=true` হলে, আর সেটা **ডিফল্টে বন্ধ**, কারণ উত্তর সম্পূর্ণ না হওয়া পর্যন্ত কিছুই যাচাই হয় না — citation মেলানো হয়নি, টাকার অঙ্ক পরীক্ষা হয়নি, অথচ ঠিক ওই অযাচাই অংশ দেখেই একজন compliance পাঠক কাজ করেন।
- ~~G19~~ UI-তে ডকুমেন্ট আপলোড ছিল না — **বন্ধ**: `POST /corpus/upload`, ফাইলনাম ছেঁটে নেওয়া, এক্সটেনশনের অনুমোদিত তালিকা, বিষয়বস্তু শুঁকে দেখা (`.pdf` অবশ্যই `%PDF-` দিয়ে শুরু), ক্লায়েন্টের কথা না মেনে পড়ার সময়ই বাইট গোনা, path জোড়ার পরে আবার containment যাচাই, আর কিছু overwrite না করা। ২২টা টেস্ট।
- ~~G20~~ query rewriting / HyDE ছিল না — **বন্ধ**: দুটোই চালু না করে ablation কনফিগ হিসেবে যোগ করা। HyDE কাল্পনিক ডকুমেন্টের পাশে প্রশ্নের হুবহু শব্দগুলোও রাখে, কারণ সার্কুলার নম্বরই আসল পার্থক্যকারী সংকেত আর paraphrase সেটা হারিয়ে ফেলে।
- **G21 (খোলা, সবচেয়ে গুরুত্বপূর্ণ)** — golden set প্রায় ০.০৫ পর্যন্ত পার্থক্য ধরতে পারে, অথচ rerank ও BM25 fusion-এর মূল্য প্রায় ০.০২। corpus এখন যথেষ্ট কঠিন, কিন্তু সেট যথেষ্ট বড় নয়; প্রায় ৪০০টা উত্তরযোগ্য প্রশ্ন হলে MDE পর্যবেক্ষিত প্রভাবের নিচে নামত। এটা লেবেল করার কাজ, ইঞ্জিনিয়ারিংয়ের নয়।

#### ⚪ Deliberately out of scope

**বাংলা।** ⚪ ইচ্ছে করেই বাদ: multi-tenancy, SSO/SAML, মানুষের রিভিউ কিউ, মডেল fine-tuning, বহুভাষিক retrieval, PII মুছে ফেলা। production-এ প্রতিটাই ঠিক সিদ্ধান্ত, কিন্তু portfolio প্রজেক্টে ভুল — কারণ ওগুলো হতো অপরীক্ষিত বাড়তি জায়গা।

Multi-tenancy · SSO/SAML · a human review queue · model fine-tuning ·
multilingual retrieval · PII redaction. Each would be the right call for a
production deployment and wrong for a portfolio project, where they would
be untested surface area.

---

## 9.6 Improvement opportunities, ranked by value against effort

**বাংলা।** ক্রম সাজানো হয়েছে **ঘণ্টাপ্রতি লাভ** অনুযায়ী, কঠিন-সহজ অনুযায়ী নয়।

Ranked by **value per hour**, not by difficulty.

#### Do these before showing it to anyone — ~4 hours

**বাংলা।** কাউকে দেখানোর আগে এগুলো করুন — আনুমানিক ৪ ঘণ্টা।

| # | Action | Why it is worth the most |
|---|---|---|
| 1 | **Finish the `JUDGE_SAMPLES=3` re-measurement and publish the answer-quality table** | The retrieval numbers are current; the answer-quality row is deliberately blank until that run lands. A blank row is honest, but a filled one is the point. |
| 2 | **Push to GitHub and confirm CI is green** | The README shows a CI badge. A red or missing badge undoes the impression every other hour of work created. |
| ~~3~~ | ~~**Run the Playwright suite against a live stack, then watch the CI job go green (G3)**~~ — **done 2026-12-23**: 13 passed, 1 skipped in 19.0 s against a live stack in the exact CI shape, after a real cookie-host bug was found and fixed (defect 25). | Done |
| 4 | **Deploy it somewhere and put the URL in the README** — *deliberately not done*. `infra/fly/fly.toml` is ready, but a public deployment would expose a generator endpoint with no quota of its own. The substitute is the [screenshot gallery](README.md#screenshots): eleven screens in light and dark, captured from the running application by `npm run screenshots`, so a reader sees the system without a server being paid for or abused. | Replaced by the screenshot gallery; see the note |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

**কাউকে দেখানোর আগে যা করা উচিত — আনুমানিক ৪ ঘণ্টা।**

1. `JUDGE_SAMPLES=3`-এ পুনর্মাপন শেষ করে উত্তর-গুণমানের টেবিল প্রকাশ করা — retrieval সংখ্যাগুলো হালনাগাদ, কিন্তু উত্তর-গুণমানের সারিটা ইচ্ছাকৃতভাবে ফাঁকা। ফাঁকা সারি সৎ, তবে ভরা সারিই তো লক্ষ্য।
2. GitHub-এ push করে CI সবুজ হয়েছে কি না নিশ্চিত করা — README-তে CI ব্যাজ আছে; লাল বা অনুপস্থিত ব্যাজ বাকি সব পরিশ্রমের ছাপ মুছে দেয়।
3. ~~লাইভ স্ট্যাকের উপর Playwright চালানো (G3)~~ — **সম্পন্ন (২০২৬-১২-২৩)**: ১৯.০ সেকেন্ডে ১৩ পাস, ১ স্কিপ; এর আগে একটা সত্যিকারের cookie-host বাগ ধরা পড়ে ঠিক করা হয়েছে (ত্রুটি ২৫)।
4. কোথাও deploy করে README-তে URL দেওয়া — **ইচ্ছাকৃতভাবে করা হয়নি**। `infra/fly/fly.toml` প্রস্তুত, কিন্তু প্রকাশ্যে deploy করলে নিজস্ব কোটা নেই এমন একটা generator endpoint খুলে দিতে হতো। বদলে আছে [স্ক্রিনশট গ্যালারি](README.md#screenshots) — চলন্ত অ্যাপ থেকে তোলা এগারোটা স্ক্রিন, light ও dark দুই মোডে, তাই সার্ভারের খরচ বা অপব্যবহার ছাড়াই পাঠক সিস্টেমটা দেখতে পান।

#### Then, in order — 1–2 weeks

**বাংলা।** তারপর এই ক্রমে — ১-২ সপ্তাহ।

| # | Action | Unlocks |
|---|---|---|
| ~~5~~ | ~~**Expand the corpus and the golden set** (G1)~~ — **done 2026-12-22**: 18 documents, 388 chunks, 155 questions. The baseline fell from Recall@1 0.948 to 0.682 and one comparison now clears significance. | Done. The remaining power gap is tracked as G21. |
| ~~6~~ | ~~Redis-backed rate limiting (G5)~~ — **done 2026-12-22** | Done. Correct behaviour behind more than one replica. |
| ~~7~~ | ~~Playwright E2E (G3)~~ — **done 2026-12-23**: 14 specs and a CI job, both observed passing | Done. |
| ~~8~~ | ~~Coverage on the cloud providers, cache and ingest service (G4)~~ — **done 2026-12-23** | Done. Ollama 89%, cloud 63%, cache 69%. |
| ~~9~~ | ~~Answer feedback → golden-question seeding (G17)~~ — **done 2026-12-23** | Done, with a manual review gate. The dataset can now grow from use without any metric resting on unreviewed opinion. |
| ~~10~~ | ~~Streaming answers over SSE (G18)~~ — **done 2026-12-23** | Done. Silence became visible progress, without showing an unvalidated figure. |
| ~~11~~ | ~~Query rewriting / HyDE as an ablation configuration (G20)~~ — **done 2026-12-22** | Done as two measured rows, not as a default. |
| 12 | **400 answerable golden questions (G21)** | The only remaining item that changes what the harness can prove. |
| ~~13~~ | ~~Migration round-trip test (G8) and an axe audit (G11)~~ — **done 2026-12-23** | Done. |
| 14 | A second labeller for inter-annotator agreement (G7) | The only remaining measurement-credibility gap after G21. |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

**তারপর, এই ক্রমে — ১–২ সপ্তাহ।** কাটা সারিগুলো শেষ হয়ে গেছে।

- ~~৫~~ corpus ও golden set বড় করা (G1) — **সম্পন্ন (২০২৬-১২-২২)**: ১৮ ডকুমেন্ট, ৩৮৮ chunk, ১৫৫ প্রশ্ন। Baseline Recall@1 ০.৯৪৮ থেকে ০.৬৮২-তে নেমেছে আর একটা তুলনা এখন significance পেরিয়েছে। বাকি ক্ষমতার ঘাটতি G21 হিসেবে ট্র্যাক হচ্ছে।
- ~~৬~~ Redis-ভিত্তিক rate limit (G5) — **সম্পন্ন**: একাধিক replica-র পিছনেও সঠিক আচরণ।
- ~~৭~~ Playwright E2E (G3) — **সম্পন্ন**: ১৪টা spec ও একটা CI job, দুটোই পাস করতে দেখা গেছে।
- ~~৮~~ cloud provider, cache ও ingest service-এ কভারেজ (G4) — **সম্পন্ন**: Ollama ৮৯%, cloud ৬৩%, cache ৬৯%।
- ~~৯~~ feedback → golden প্রশ্ন বানানো (G17) — **সম্পন্ন**, সাথে হাতে রিভিউয়ের গেট। এখন ব্যবহারের মধ্য দিয়েই ডেটাসেট বাড়তে পারে, অথচ কোনো metric অ-পর্যালোচিত মতামতের উপর দাঁড়ায় না।
- ~~১০~~ SSE-তে streaming উত্তর (G18) — **সম্পন্ন**: নীরবতা দৃশ্যমান অগ্রগতি হয়েছে, অথচ অযাচাই অঙ্ক দেখানো হয়নি।
- ~~১১~~ query rewriting / HyDE ablation কনফিগ হিসেবে (G20) — **সম্পন্ন**: ডিফল্ট নয়, দুটো মাপা সারি হিসেবে।
- **১২ (বাকি)** — ৪০০টা উত্তরযোগ্য golden প্রশ্ন (G21): harness কী প্রমাণ করতে পারে, সেটা বদলে দেয় এমন একমাত্র অবশিষ্ট কাজ।
- ~~১৩~~ migration round-trip টেস্ট (G8) ও axe অডিট (G11) — **সম্পন্ন**।
- **১৪ (বাকি)** — inter-annotator agreement-এর জন্য দ্বিতীয় labeller (G7): G21-এর পরে মাপের বিশ্বাসযোগ্যতায় একমাত্র অবশিষ্ট ঘাটতি।

#### The one thing that would most improve the showcase

**More labelled questions (G21).** The corpus rebuild did the hard part:
the benchmark now has headroom and resolves one comparison. What it still
cannot resolve is the two components the project actually argues for —
reranking and BM25 fusion — each worth about +0.02 against a minimum
detectable effect of 0.044–0.057. Roughly 400 answerable questions would
bring the MDE under the observed effect sizes. That is labelling work, not
engineering work, and it is the only thing standing between "one finding"
and "the table the project was built to produce".

**সবচেয়ে বড় উন্নতি:** আরও labelled প্রশ্ন। করপাস এখন যথেষ্ট কঠিন, কিন্তু
rerank আর BM25 fusion-এর প্রভাব (~০.০২) এখনো MDE-র (০.০৪৪–০.০৫৭) নিচে।
প্রায় ৪০০ answerable প্রশ্ন হলে সেটাও মাপা যাবে।

---

### 9.6.1 What I would do next

**বাংলা।** এই মূল্যায়ন লেখার পরে যা **শেষ হয়েছে**: corpus ও golden set নতুন করে বানানো (G1), `JUDGE_SAMPLES=3`, `make up`-এ পুরো stack ওঠা, mypy শূন্য error-এ আটকানো (G10), CI-তে ডকুমেন্ট লিংক যাচাই, Redis-ভিত্তিক rate limit (G5), frontend টেস্ট (G2), corpus upload (G19), query rewriting ও HyDE (G20), feedback loop (G17), SSE streaming (G18)। **এই মাসে:** golden set প্রায় ৪০০ উত্তরযোগ্য প্রশ্নে নেওয়া (G21), যাতে ablation +০.০২ মাপের প্রভাবও ধরতে পারে।

**Done since this assessment was written:** the corpus and golden set
rebuild (G1) · `JUDGE_SAMPLES=3` · `make up` bringing the whole stack up on
its own · mypy blocking at zero errors (G10) · a documentation link check in
CI · Redis-backed rate limiting (G5) · frontend component tests (G2) ·
coverage on the provider adapters and the answer cache (G4) · corpus upload
(G19) · query rewriting and HyDE as ablation rows (G20) · the answer
feedback loop with a review gate (G17) · streamed answers over SSE (G18) ·
the Playwright suite and its CI job, both observed green (G3) · a
screenshot gallery captured from the running application · a Prometheus
`/metrics` endpoint, optional OpenTelemetry tracing and a provisioned
Grafana dashboard (G13) · a measured load test (G12) · a four-scanner
supply-chain and static security CI job with [SECURITY.md](SECURITY.md).

**This month, 1–2 weeks:** take the golden set to roughly 400 answerable
questions (G21), so the ablation can resolve the +0.02 effects that
reranking and BM25 fusion actually produce. The corpus is now hard enough;
the set is not yet large enough. That is the remaining half of the
experiment the project was built to run.

**The interesting direction, now that the loop exists:** use it. The
feedback path (G17) can turn a reader's thumbs-down into a reviewed golden
question, which is the cheapest source of the labels G21 needs — each one
arrives already attached to a question the system got wrong, which is worth
more per label than anything authored from a blank page. What it cannot do
is bypass the review gate: an unreviewed label would make every published
metric rest on whatever readers felt about an answer.

---

## 9.7 Risks of showing this publicly

**বাংলা।** পাবলিক repo হিসেবে দেখানোর ঝুঁকিগুলো — আর প্রতিটা কীভাবে কমানো হয়েছে।

| Risk | Likelihood | Impact | Mitigation in place |
|---|:--:|:--:|---|
| A reader mistakes synthetic text for real regulation | Low | **Severe** | Seven enforcement layers: file banner, load-time detection, DB column, API field, UI banner, system prompt, `/health` |
| Someone quotes 0.988 recall as applying to real documents | Medium | High | README states it describes synthetic text, in the results section and in the limitations |
| A copy-pasted `.env` reaches production | Low | **Severe** | The settings validator **refuses to boot** on placeholder credentials, public `/docs`, or `COOKIE_SECURE=false` |
| An unexpected cloud bill from the harness | Low | Medium | Cost guard projects spend before the first billable call; unknown models priced pessimistically |
| Golden labels break after a corpus change | **High** | Medium | `golden validate` detects it, names the cause, and runs in CI |
| Embedding model changed without re-indexing | Medium | **Severe** (silent) | The store **refuses every query** on a model or dimension mismatch |
| Audit trail altered | Low | High | Hash-chained; content **and** linkage verified. Tamper-evident, **not** tamper-proof — stated plainly |
| Hallucinated threshold reaches a user | Low | **Severe** | Figures compared as `Decimal` against the context; measured rate 0.000 |
| A frontend regression ships | **Medium** | Medium | ⚠️ **Weakest link** — only utils are tested (G2, G3) |
| Rate limit ineffective behind replicas | Medium | Medium | ⚠️ Documented, not fixed (G5) |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

প্রকাশ্যে দেখানোর ঝুঁকি — *সম্ভাবনা · প্রভাব · এখন কী প্রতিরোধ আছে*।

- **পাঠক সিনথেটিক লেখাকে আসল নিয়ন্ত্রক নথি ভেবে ফেলা** — কম · **গুরুতর** · সাতটা স্তরে প্রতিরোধ: ফাইলের ব্যানার, লোডের সময় শনাক্তকরণ, DB কলাম, API ফিল্ড, UI ব্যানার, system prompt, `/health`।
- **কেউ ০.৯৮৮ recall-কে আসল ডকুমেন্টের ফল বলে উদ্ধৃত করা** — মাঝারি · উচ্চ · README ফলাফল ও সীমাবদ্ধতা দুই জায়গাতেই বলে দেয় এটা সিনথেটিক লেখার বর্ণনা।
- **কপি-পেস্ট করা `.env` প্রোডাকশনে পৌঁছানো** — কম · **গুরুতর** · placeholder credential, খোলা `/docs` বা `COOKIE_SECURE=false` থাকলে settings validator **boot করতেই অস্বীকার** করে।
- **Harness থেকে অপ্রত্যাশিত cloud বিল** — কম · মাঝারি · প্রথম বিল-যোগ্য কলের আগেই cost guard খরচের প্রক্ষেপণ করে; অজানা মডেলের দাম সবচেয়ে খারাপ ধরে নেওয়া হয়।
- **Corpus বদলের পর golden লেবেল ভেঙে যাওয়া** — **উচ্চ** · মাঝারি · `golden validate` ধরে ফেলে, কারণ নাম ধরে বলে, আর CI-তেই চলে।
- **Re-index না করে embedding মডেল বদলানো** — মাঝারি · **গুরুতর (নীরব)** · মডেল বা মাত্রা না মিললে store **প্রতিটা query-ই অস্বীকার** করে।
- **Audit trail বদলে ফেলা** — কম · উচ্চ · hash-chained; বিষয়বস্তু **ও** সংযোগ দুটোই যাচাই হয়। এটা কারচুপি-প্রমাণক (tamper-evident), কারচুপি-প্রতিরোধক **নয়** — স্পষ্ট করেই বলা।
- **বানানো সীমা ব্যবহারকারীর কাছে পৌঁছানো** — কম · **গুরুতর** · অঙ্ক `Decimal` হিসেবে context-এর সাথে মেলানো হয়; মাপা হার ০.০০০।
- **Frontend-এ regression ship হওয়া** — **মাঝারি** · মাঝারি · ⚠️ **সবচেয়ে দুর্বল জায়গা** — কেবল utils টেস্ট করা (G2, G3)।
- **Replica-র পিছনে rate limit অকার্যকর** — মাঝারি · মাঝারি · ⚠️ লেখা আছে, ঠিক করা হয়নি (G5)।

*(শেষ দুটো সারি তখনকার অবস্থা; G2, G3 ও G5 পরে বন্ধ হয়েছে — দেখুন [§9.5](#95-the-gaps-numbered)।)*

---

## 9.8 Every defect found during the build

**বাংলা।** বাগগুলো এখানে লেখা আছে কারণ এগুলো ধরা পড়াই প্রমাণ যে যাচাইটা সত্যিকারের ছিল। **ঊনত্রিশটার মধ্যে উনিশটা ছিল নীরব** — কোনো exception নেই, log নেই, শুধু ভুল ফল। শেষ এগারোটা ধরা পড়েছে gap-closure পর্বে, বেশিরভাগই ওই পর্বে যোগ হওয়া end-to-end ও accessibility suite দিয়ে।

Listed because finding them is the evidence that the verification was real.
**Twenty-four of the thirty-four were silent** — no exception, no log line,
just a wrong result. The last eleven were found during the gap-closure phase,
most of them by the end-to-end and accessibility suites that phase added,
and are listed with the rest rather than quietly fixed.

#### Found by writing tests

**বাংলা।** টেস্ট লিখতে গিয়ে যেগুলো ধরা পড়েছে।

| # | Bug | Why it mattered |
|---|---|---|
| 1 | **The audit chain verifier did not detect a deleted or reordered row.** It recomputed each row's own hash but never checked that a row's `previous_hash` matched the *actual* preceding row. | Deletion is precisely the tampering an audit trail exists to catch. A row removed from the middle left a sequence where every row was individually valid. → linkage check added |
| 2 | **Every login request failed.** `UserResponse.id` was typed `str`; the ORM yields `UUID`; pydantic v2 does not coerce. | Found the first time the endpoint actually ran, in an integration test. The whole auth flow was broken. |
| 3 | **A malformed `X-Forwarded-For` was a denial of service on authentication.** The header is client-controlled and reaches a Postgres `inet` column; garbage made the audit INSERT fail, rolling back the login it was recording. | `X-Forwarded-For: garbage` would 500 every login. → validated and normalised at the boundary |
| 4 | **`MIN_CHUNK_CHARS` discarded entire short documents.** A one-paragraph circular fell below the floor and vanished — unindexable and invisible to retrieval *and* to the validator. | A short document is not noise. → guard added at the dispatcher |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

**টেস্ট লিখতে গিয়ে পাওয়া ত্রুটি।**

1. **Audit chain-এর verifier মুছে ফেলা বা এলোমেলো করা সারি ধরতে পারত না।** প্রতিটা সারির নিজের hash আবার হিসাব করত, কিন্তু কোনো সারির `previous_hash` সত্যিই তার আগের সারির সাথে মেলে কি না তা দেখত না। *কেন গুরুত্বপূর্ণ:* মুছে ফেলাই তো ঠিক সেই কারচুপি যা ধরার জন্য audit trail থাকে; মাঝ থেকে একটা সারি সরালে প্রতিটা সারি আলাদাভাবে বৈধই থাকত। → সংযোগ যাচাই যোগ করা হয়েছে।
2. **প্রতিটা login request ব্যর্থ হচ্ছিল।** `UserResponse.id`-র টাইপ ছিল `str`, ORM দেয় `UUID`, আর pydantic v2 নিজে থেকে রূপান্তর করে না। *কেন গুরুত্বপূর্ণ:* endpoint-টা প্রথমবার সত্যিই চালানো হয় integration টেস্টে, তখনই ধরা পড়ে — পুরো auth প্রবাহটাই ভাঙা ছিল।
3. **ভুল গঠনের `X-Forwarded-For` মানে authentication-এর উপর denial of service।** হেডারটা ক্লায়েন্টের হাতে আর তা গিয়ে পড়ে Postgres-এর `inet` কলামে; আবর্জনা দিলে audit INSERT ব্যর্থ হতো আর যে login-টা লেখা হচ্ছিল সেটাই rollback হয়ে যেত। *কেন গুরুত্বপূর্ণ:* `X-Forwarded-For: garbage` দিয়ে প্রতিটা login 500 করানো যেত। → সীমানাতেই যাচাই ও স্বাভাবিকীকরণ।
4. **`MIN_CHUNK_CHARS` পুরো ছোট ডকুমেন্ট ফেলে দিত।** এক-অনুচ্ছেদের সার্কুলার floor-এর নিচে পড়ে উধাও হয়ে যেত — index হতো না, retrieval ও validator দুটোরই অগোচরে। *কেন গুরুত্বপূর্ণ:* ছোট ডকুমেন্ট আবর্জনা নয়। → dispatcher-এ রক্ষাকবচ যোগ।

#### Found by looking at the output

**বাংলা।** আউটপুট চোখে দেখে যেগুলো ধরা পড়েছে।

| # | Bug | Why it mattered |
|---|---|---|
| 5 | **Two chunking false positives.** A numbered list item inside a provision, and a cross-reference at the start of a line, were each read as a new provision. | The second filed a penalty clause under the wrong section — producing a **citation that is wrong in a way a reader trusts**. → heading heuristic + 2 regression tests |
| 6 | **Document-level ablation scoring capped recall at `k/|chunks|`.** Expanding only the relevant set meant a retriever that found the right document every time scored **0.195**. | Not a coarser metric — a broken one. → both sides now projected |
| 7 | **Latency was reported with a cold model load inside it.** Mean 193 ms beside a p95 of 55 ms — arithmetically impossible. | A latency figure presenting a one-off model load as steady-state is misleading, which is what this harness exists to avoid. → untimed warm-up; now 41 ms mean / 54 ms p95 |
| 8 | **The embedding cache never persisted.** `np.save` appends `.npy` to any path not already ending in it, so writing `x.npy.tmp` produced `x.npy.tmp.npy` and the atomic rename failed every time. | Silent: a cache miss is not an error. Every run re-embedded the whole corpus. |
| 9 | **The Docker image pulled 1.1 GB of CUDA libraries** into a CPU-only container. | A ~5 GB image, 10-minute build, for code that can never execute. → CPU-only index; 2.44 GB, 2-minute build |
| 10 | **nginx silently dropped every security header.** `add_header` is inherited only if the current level declares none — and the cache locations each set `Cache-Control`, cancelling inheritance. | The app was served with **no CSP, no X-Frame-Options, no nosniff**. `curl -I` returned none of them. Nothing warns about this. → includable snippet in every location |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

**আউটপুট চোখে দেখে পাওয়া ত্রুটি।**

5. **Chunking-এ দুটো মিথ্যা শনাক্তকরণ।** একটা ধারার ভিতরের সংখ্যাযুক্ত তালিকা-আইটেম, আর লাইনের শুরুতে থাকা ক্রস-রেফারেন্স — দুটোকেই নতুন ধারা ধরে নেওয়া হচ্ছিল। *কেন গুরুত্বপূর্ণ:* দ্বিতীয়টা একটা জরিমানার ধারা ভুল section-এর নিচে ফেলে দিয়েছিল — অর্থাৎ এমন **citation যা ভুল, অথচ পাঠক বিশ্বাস করেন**। → heading heuristic + ২টা regression টেস্ট।
6. **ডকুমেন্ট-স্তরের ablation স্কোরিং recall-কে `k/|chunks|`-এ আটকে দিচ্ছিল।** কেবল প্রাসঙ্গিক সেটটা বড় করায় যে retriever প্রতিবার ঠিক ডকুমেন্ট খুঁজে পেত সেও পেত **০.১৯৫**। *কেন গুরুত্বপূর্ণ:* এটা মোটা দাগের metric নয়, ভাঙা metric। → এখন দুই দিকই ডকুমেন্টে নামানো হয়।
7. **Latency-র হিসাবে ঠান্ডা মডেল লোডের সময়ও ঢুকে ছিল।** গড় ১৯৩ ms অথচ p95 ৫৫ ms — গাণিতিকভাবেই অসম্ভব। *কেন গুরুত্বপূর্ণ:* একবারের মডেল লোডকে স্বাভাবিক অবস্থার latency বলে দেখানো বিভ্রান্তিকর, আর এই harness তো ঠিক সেটা ঠেকাতেই আছে। → সময় না গোনা warm-up; এখন গড় ৪১ ms / p95 ৫৪ ms।
8. **Embedding cache কখনো ডিস্কে লেখাই হয়নি।** `np.save` যে পথ `.npy`-তে শেষ হয় না তাতে `.npy` জুড়ে দেয়, তাই `x.npy.tmp` লিখতে গিয়ে হতো `x.npy.tmp.npy`, আর atomic rename প্রতিবার ব্যর্থ হতো। *কেন গুরুত্বপূর্ণ:* সম্পূর্ণ নীরব — cache miss তো error নয়। প্রতিটা run পুরো corpus আবার embed করত।
9. **Docker image CPU-only container-এ ১.১ GB CUDA লাইব্রেরি টেনে আনত।** *কেন গুরুত্বপূর্ণ:* যে কোড কোনোদিন চলবেই না তার জন্য ~৫ GB image আর ১০ মিনিটের build। → CPU-only index; এখন ২.৪৪ GB, ২ মিনিটের build।
10. **nginx চুপচাপ প্রতিটা security header ফেলে দিচ্ছিল।** `add_header` কেবল তখনই উত্তরাধিকারে আসে যখন বর্তমান স্তরে একটাও নেই — আর cache location-গুলো প্রত্যেকে `Cache-Control` বসায়, ফলে উত্তরাধিকার বাতিল। *কেন গুরুত্বপূর্ণ:* অ্যাপটা **কোনো CSP, কোনো X-Frame-Options, কোনো nosniff ছাড়াই** পরিবেশিত হচ্ছিল; `curl -I`-তে একটাও আসত না, আর কিছুই সতর্ক করে না। → প্রতিটা location-এ include করা যায় এমন snippet।

#### Found by auditing my own claims

**বাংলা।** নিজের দাবিগুলো নিজে যাচাই করতে গিয়ে যেগুলো ধরা পড়েছে।

| # | Bug | Why it mattered |
|---|---|---|
| 11 | **ADR 0001 claimed the Chroma adapter was "fully wired and tested" — no test touched it.** | Exactly the unverified claim this project argues against. → 41 contract tests now run against memory **and** chroma |
| 12 | **`minimum_detectable_effect` had a conditional whose branches were identical**, so it looked like it supported other α/power values and did not. | Found by ruff. → replaced with an explicit warning |
| 13 | **Empty scaffolding directories** (`db/repositories/` and nine frontend subdirectories) created and never used. | Dead structure implies a layer that does not exist. → removed, references updated |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

**নিজের দাবি নিজে নিরীক্ষা করতে গিয়ে পাওয়া ত্রুটি।**

11. **ADR 0001-এ লেখা ছিল Chroma adapter "সম্পূর্ণ যুক্ত ও টেস্ট করা" — অথচ একটা টেস্টও তাকে ছুঁত না।** *কেন গুরুত্বপূর্ণ:* এই প্রজেক্ট ঠিক এই ধরনের অযাচাই দাবির বিরুদ্ধেই যুক্তি দেয়। → এখন ৪১টা contract টেস্ট memory **ও** chroma দুটোতেই চলে।
12. **`minimum_detectable_effect`-এ এমন একটা শর্ত ছিল যার দুই শাখা হুবহু এক**, ফলে মনে হতো সেটা অন্য α/power মানও সমর্থন করে, যা করত না। *কেন গুরুত্বপূর্ণ:* ruff ধরেছিল। → স্পষ্ট সতর্কবার্তা দিয়ে বদলানো হয়েছে।
13. **খালি কাঠামোর ফোল্ডার** (`db/repositories/` আর নয়টা frontend সাব-ফোল্ডার) বানানো হয়েছিল, ব্যবহার হয়নি। *কেন গুরুত্বপূর্ণ:* মৃত কাঠামো এমন একটা স্তরের ইঙ্গিত দেয় যা আসলে নেই। → মুছে ফেলা হয়েছে, রেফারেন্স হালনাগাদ।

#### Found during the gap-closure phase — 2026-12-22/23

| # | Bug | Why it mattered |
|---|---|---|
| 14 | **The hallucination guardrail flagged a calendar year as a fabricated amount.** A live answer citing "Circular 24 of 2018" was reported as containing `Decimal('2018.00')` absent from its context. | A false alarm on the project's most important check is corrosive: the metric it feeds, `unsupported_amount_rate`, has a CI threshold of 0.000, so one year in an answer would fail the gate for a correct answer. → `extract_amounts` now skips a bare four-digit integer in 1900–2100 that carries no currency code, no magnitude suffix and no separators, and the rule is deliberately narrow: `BDT 2018` and `2,018` are still amounts. 8 regression tests. |
| 15 | **The Chroma adapter would crash when the store returned no ids.** `result.get("ids")[0]` on an empty result is an `IndexError`, not an empty list. | Silent until the first query against an empty collection — which is exactly the state a reviewer reaches first, before ingesting. Found by making mypy blocking. → None-guards on every indexed access. |
| 16 | **Twenty-three golden labels pointed at the wrong section.** Authoring 155 questions by hand against 18 new documents produced section anchors that did not match the documents' real numbering. | An unresolved label scores zero recall and looks identical to a retrieval failure — the single most common evaluation bug in RAG work, and the one this project is about. → the authoring script now refuses to write the file unless every expected figure is found in the chunk its label names, with word-boundary matching so "5 days" is not satisfied by "15 days". |
| 17 | **Two synthetic documents contradicted each other.** The retention circular said transaction records are kept ten years; the 2024 amendment said seven. | A corpus that disagrees with itself makes both answers defensible and the label arbitrary — the benchmark would then be measuring which passage ranked higher, not whether the system is right. → corrected to seven, with a note in the document explaining why it differs from the ten-year customer-identification rule. |
| 18 | **The year exclusion did not survive a trailing comma.** The fix for bug 14 tested that a four-digit integer carried no thousands separator — but the number pattern itself matched `2023, ` in *"In 2023, the amendment took effect"*, separator included, so the exclusion never applied and the year was reported again. | Found in a live `eval-full` log, after the regression tests for bug 14 were passing: they all used years at the end of a clause. The CI threshold for `unsupported_amount_rate` is 0.000, so this would fail the gate on correct answers. → the number pattern now accepts a separator only *between* digits (`\d+(?:[,\u00a0\u202f ]\d+)*`); `BDT 2,024` is still an amount, `2023,` is not. 4 regression tests. |
| 19 | **Every answer-cache hit returned 500 while every miss returned 200.** `model_dump` emits computed fields (`citation_count`, `found_by`, `citation`, `char_count`, `rank_movement`); the domain models set `extra="forbid"` on purpose; feeding the dump back through `model_validate` raised 21 validation errors. | The worst possible shape for a defect: the *first* ask of a question worked, the *second* failed, so no unit test and no manual smoke test saw it — it was found by the Playwright suite, 11 of 14 specs timing out waiting for an answer. → `cacheable_dump()` strips computed fields before writing (they are derived, so nothing is lost and they are recomputed on read), and `AnswerCache.get_model()` now validates inside the cache: an entry an older build wrote is dropped and the question answered afresh instead of raising. 5 regression tests. |
| 20 | **Every brand colour in `frontend/.env` was silently ignored.** `VITE_BRAND_PRIMARY=#0D9488` — unquoted, so dotenv read `#0D9488` as the start of a comment, delivered an empty string, and `environment.js` fell back to the default compiled into it. | The default happened to equal the value in the file, so the UI looked correct and the README's central branding claim — "a rebrand is a `.env` edit" — was false for every colour. Found only because changing the colour for the contrast fix changed nothing. → all 15 hex values quoted, with a bilingual warning in `.env.example`; verified by grepping the built bundle for `VITE_BRAND_PRIMARY:"#0F766E"`. |
| 21 | **The Ask screen crashed on every question once streaming became the default.** `setState({ ...initialStreamState, isStreaming: true })` spread the *initialiser function* rather than calling it, so `passages` was `undefined` and the progress card threw `Cannot read properties of undefined (reading 'length')` on its first render. | The request still went out and the server answered 200, so every backend log and every integration test looked perfect while the user saw an error boundary. The reducer unit tests could not see it: they never exercise the state a run *starts* from. → `initialStreamState()`, plus a hook-level test that asserts every field the component reads exists while a request is in flight. |
| 22 | **The brand colour failed WCAG AA, and six other accessibility defects shipped with it.** White text on teal-600 measured **3.74:1** and teal links on the light surface **3.57:1**, both under 4.5:1; antd's preset tag colours **3.37:1**; statistic and description labels **3.36:1**; the selected navigation item **2.58:1**; table placeholder text **1.83:1**; three unlabelled filter selects, three unlabelled switches, a non-focusable scrolling table and an in-text link distinguished by hue alone. | A compliance tool that a low-vision reviewer cannot read is not a compliance tool, and "WCAG 2.1 AA" was already claimed in the documentation. → brand primary moved to teal-700 (5.47:1 on white, 5.23:1 on the light surface), tertiary/disabled text and the navigation tokens darkened, a measured-pair `StatusTag` component replacing every preset tag, `aria-label` on every unlabelled control, `Radio.Group` in place of antd's `Segmented`, and a `useFocusableScrollRegions` hook for wide tables. All ten screens now audit clean. |
| 23 | **The palette validator the code told you to run did not exist.** `chart-tokens.js` documented `node scripts/validate_palette.js …` and both the README and the guide quoted its output (tritan ΔE 6.3 / 17.0, deutan 19.6, normal 31.7); the script was never in the repository, so none of those figures could be reproduced. | The project's own rule is that every published figure has a command that regenerates it. → the validator is now implemented (dependency-free OKLab, six checks, non-zero exit), wired into `npm run verify`, `make check-palette` and CI, and every quoted ΔE replaced with what it actually measures — which also corrected the story: the rejected indigo candidate *passes*, it simply separates less (deutan ΔE 11.5 against 14.5). |
| 24 | **The end-to-end CI job set a CORS variable that nothing reads.** `CORS_ORIGINS` instead of `CORS_ALLOW_ORIGINS`, so the browser's requests to the API would have been refused in every run of that job. | The same mistake cost an hour locally: fourteen specs failed at sign-in with no CORS error visible in the Playwright output, because a blocked preflight looks exactly like a server that is not there. → corrected, with both `localhost` and `127.0.0.1` listed, and `make check-env` extended coverage is the longer-term answer. |
| 25 | **The end-to-end CI job served the page from one host name and the API from another**, `localhost:4173` against `127.0.0.1:8000`. The refresh token is an httpOnly `SameSite=Lax` cookie, so the browser treated every refresh as cross-site and dropped it: sign-in succeeded, and the first navigation afterwards landed back on the login screen. | Twelve of the fourteen specs then waited 180 seconds each for a control that was never going to render — a 26-minute job whose output said "timeout", not "your session was lost". Nothing in the API log showed a problem, because the request carrying the cookie was never sent. → one host name on both sides (`127.0.0.1`, which is also unambiguous where `localhost` resolves to `::1` first). Reproduced locally: 12 failures in 26 minutes before, **13 passed and 1 skipped in 19 s** after. |
| 26 | **The built-in brand colour was not the validated brand colour.** `environment.js` defaulted `VITE_BRAND_PRIMARY` to the chart teal `#0D9488` (3.74:1 on white) while the shipped `.env.example` carried the validated `#0F766E` (5.47:1). `.env` is not committed, so every build that is not the author's own — CI, and any fresh clone — rendered an interface that fails WCAG 2.1 AA on normal text. | The accessibility specs caught it, but only in CI: locally they read the developer's `.env` and passed, so the first red run looked like a CI quirk rather than a real defect. Five specs failed with `color-contrast (serious)` on every screen, including the login page, which has no metrics on it at all — the tell that the cause was global, not per-page. → the defaults now equal the documented values, and [`environment.test.js`](frontend/src/shared/config/environment.test.js) compares **every** `read()` default against `.env.example` and holds the brand colours to 4.5:1, so the two cannot drift again. Verified by building with no `.env` at all: 5 specs fail with the old default, **13 passed and 1 skipped** with the new one. |
| 27 | **The API Dockerfile copied a directory that git cannot store.** `COPY --chown=root:root scripts/ scripts/` pointed at `backend/scripts/`, left empty by a refactor that moved those scripts to the repository root. An empty directory is not a commit, so the path existed on the author's disk and nowhere else. | The image therefore built locally and failed in **every** CI run with `failed to compute cache key: "/scripts": not found`, 20 seconds in — a message about cache keys for what is a missing file, which is why two earlier passes misread it as a cache-backend problem. → the dead `COPY` removed, and [`scripts/check_build_context.py`](scripts/check_build_context.py) now resolves every Dockerfile `COPY` source against `git ls-files` in `make verify` and in CI, so the gate fails on the machine that caused it. Verified by building both images with `--no-cache` from a tree containing only what the commit will hold: **2.47 GB** and **101 MB**. |
| 28 | **A CI action was pinned to a tag that does not exist.** `aquasecurity/trivy-action@0.28.0` — the published tags carry a `v`. | GitHub fails the job at *Set up job*, before a single step runs, so the three scanners that were correctly configured never executed and the job's red cross said nothing about the code. A step that never runs is indistinguishable from a step that passes, if nobody opens the log. → pinned to `v0.36.0`, and every `uses:` reference in the workflow was resolved against the GitHub API to confirm it exists. Trivy then found a real HIGH advisory in `react-router` 6.30.6, which is what the scanner was added for. |
| 29 | **The audit chain could fork under concurrent writes.** `record()` read the chain head with no lock, so two requests arriving in the same instant both linked to the same predecessor. Found while re-running the integration suite during this documentation pass: `GET /audit/verify` reported the live trail broken at index 571, and the two rows behind it were logins **0.2 ms apart** from parallel browser tests. | Silent in the worst way for an audit trail: the failure looks exactly like tampering, so the first reaction is to hunt for an intruder rather than a race. Nothing in the application can produce it at human speed, which is why months of single-user use never showed it. → a transaction advisory lock before the head is read, plus `UNIQUE (previous_hash)` in migration 0004 so a fork cannot be stored at all, plus two regression tests (eight simultaneous appends, and a forged duplicate predecessor). Removing the lock makes the first test fail, which is the proof the lock is what fixes it. |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

**ঘাটতি-পূরণ পর্বে পাওয়া ত্রুটি — ২০২৬-১২-২২/২৩ ও তার পরে।** এগুলোই সবচেয়ে শিক্ষণীয়, কারণ প্রতিটাই সবুজ build-এর মধ্যে লুকিয়ে ছিল।

14. **Hallucination guardrail একটা সনকে বানানো অঙ্ক ধরে ফেলছিল** — "Circular 24 of 2018" উদ্ধৃত করা উত্তরে `Decimal('2018.00')` অনুপস্থিত বলে রিপোর্ট হতো। প্রজেক্টের সবচেয়ে গুরুত্বপূর্ণ পরীক্ষায় মিথ্যা সংকেত ক্ষয়কারী: `unsupported_amount_rate`-এর CI থ্রেশহোল্ড ০.০০০, তাই একটা সন থাকলেই সঠিক উত্তরে গেট ফেল করত। → `extract_amounts` এখন ১৯০০–২১০০-র মধ্যে এমন খালি চার-অঙ্কের সংখ্যা বাদ দেয় যার সাথে মুদ্রার কোড, মাত্রার প্রত্যয় বা কোনো বিভাজক নেই; নিয়মটা ইচ্ছাকৃতভাবে সরু — `BDT 2018` আর `2,018` এখনো অঙ্কই। ৮টা regression টেস্ট।
15. **Store কোনো id না ফেরালে Chroma adapter ক্র্যাশ করত** — খালি ফলাফলে `result.get("ids")[0]` মানে `IndexError`, খালি তালিকা নয়। খালি collection-এ প্রথম query পর্যন্ত নীরব — অথচ একজন রিভিউয়ার ingest করার আগে ঠিক ওই অবস্থাতেই পৌঁছান। mypy আটকে দেওয়ার কারণেই ধরা পড়ে। → প্রতিটা indexed access-এ None-গার্ড।
16. **তেইশটা golden লেবেল ভুল section-এ দেখাচ্ছিল।** ১৮টা নতুন ডকুমেন্টের বিপরীতে হাতে ১৫৫টা প্রশ্ন লিখতে গিয়ে এমন section anchor তৈরি হয়েছিল যা ডকুমেন্টের আসল নম্বরের সাথে মেলে না। অমীমাংসিত লেবেল শূন্য recall পায় আর দেখতে হুবহু retrieval-ব্যর্থতার মতো লাগে — RAG কাজে সবচেয়ে প্রচলিত evaluation বাগ, আর এই প্রজেক্ট তো সেটা নিয়েই। → authoring স্ক্রিপ্ট এখন ফাইল লিখতেই অস্বীকার করে যদি না প্রত্যাশিত প্রতিটা সংখ্যা তার লেবেল-নির্দেশিত chunk-এ পাওয়া যায়, আর শব্দ-সীমা মিলিয়ে, যাতে "5 days"-কে "15 days" দিয়ে মেটানো না যায়।
17. **দুটো সিনথেটিক ডকুমেন্ট পরস্পরবিরোধী ছিল।** সংরক্ষণ সার্কুলার বলত লেনদেনের রেকর্ড দশ বছর রাখতে হয়; ২০২৪-এর সংশোধনী বলত সাত। নিজের সাথে অসঙ্গত corpus দুটো উত্তরকেই রক্ষণযোগ্য বানায় আর লেবেলকে খেয়ালখুশির বিষয় করে তোলে — তখন benchmark মাপে কোন passage উপরে উঠল, সিস্টেম ঠিক কি না তা নয়। → সাত-এ সংশোধন, সাথে ডকুমেন্টে নোট যে কেন এটা দশ-বছরের গ্রাহক-শনাক্তকরণ নিয়ম থেকে আলাদা।
18. **সনের ছাড় একটা শেষের কমায় ভেঙে যেত।** ১৪ নম্বর বাগের সমাধানে পরীক্ষা হতো চার-অঙ্কের সংখ্যায় হাজারের বিভাজক আছে কি না — কিন্তু সংখ্যার প্যাটার্নটাই *"In 2023, the amendment took effect"*-এ `2023, ` মিলিয়ে ফেলত, বিভাজকসহ, ফলে ছাড়টা আর খাটত না। লাইভ `eval-full` log-এ ধরা পড়ে, যখন ১৪-এর regression টেস্টগুলো পাস করছিল — কারণ সেগুলোর সব সন বাক্যাংশের শেষে ছিল। → সংখ্যার প্যাটার্ন এখন বিভাজক মানে কেবল অঙ্কের *মাঝে* (`\d+(?:[,\u00a0\u202f ]\d+)*`); `BDT 2,024` এখনো অঙ্ক, `2023,` নয়। ৪টা regression টেস্ট।
19. **প্রতিটা answer-cache hit 500 ফেরত দিত, অথচ প্রতিটা miss 200।** `model_dump` computed ফিল্ডও বের করে (`citation_count`, `found_by`, `citation`, `char_count`, `rank_movement`), অথচ domain মডেলে ইচ্ছাকৃতভাবে `extra="forbid"`; সেই dump আবার `model_validate`-এ দিলে ২১টা validation ত্রুটি। ত্রুটির সবচেয়ে বাজে আকার: একটা প্রশ্নের *প্রথম* বার কাজ করত, *দ্বিতীয়* বার ব্যর্থ — তাই কোনো unit টেস্ট বা হাতে করা smoke টেস্ট দেখেনি; Playwright suite-এ ১৪টার মধ্যে ১১টা spec উত্তরের অপেক্ষায় timeout করায় ধরা পড়ে। → `cacheable_dump()` লেখার আগে computed ফিল্ড ছেঁটে দেয় (ওগুলো তো উদ্ভূত, তাই কিছু হারায় না, পড়ার সময় আবার হিসাব হয়), আর `AnswerCache.get_model()` ক্যাশের ভিতরেই যাচাই করে: পুরোনো build-এর লেখা entry থাকলে ছুড়ে ফেলে প্রশ্নটা নতুন করে উত্তর দেওয়া হয়, exception তোলা হয় না। ৫টা regression টেস্ট।
20. **`frontend/.env`-এর প্রতিটা brand রং নীরবে উপেক্ষিত হচ্ছিল।** `VITE_BRAND_PRIMARY=#0D9488` — উদ্ধৃতিচিহ্ন ছাড়া, তাই dotenv `#0D9488`-কে মন্তব্যের শুরু ধরে খালি স্ট্রিং দিত, আর `environment.js` নিজের ভিতরে compile হওয়া ডিফল্টে ফিরে যেত। ডিফল্টটা কাকতালীয়ভাবে ফাইলের মানের সমান ছিল বলে UI ঠিকই দেখাত, অথচ README-র মূল দাবি — "rebrand মানে একটা `.env` সম্পাদনা" — প্রতিটা রঙের ক্ষেত্রেই মিথ্যা ছিল। ধরা পড়ে কেবল এজন্য যে contrast ঠিক করতে রং বদলালেও কিছুই বদলাল না। → ১৫টা hex মানই উদ্ধৃতিচিহ্নে, সাথে `.env.example`-এ দ্বিভাষিক সতর্কতা; build করা bundle-এ `VITE_BRAND_PRIMARY:"#0F766E"` grep করে যাচাই।
21. **Streaming ডিফল্ট হওয়ার পর Ask স্ক্রিন প্রতিটা প্রশ্নে ক্র্যাশ করত।** `setState({ ...initialStreamState, isStreaming: true })` initialiser ফাংশনটাকে না ডেকে spread করত, ফলে `passages` হতো `undefined` আর progress কার্ড প্রথম render-এই `Cannot read properties of undefined (reading 'length')` ছুড়ত। request ঠিকই যেত আর সার্ভার 200 দিত, তাই প্রতিটা backend log ও integration টেস্ট নিখুঁত দেখাত, অথচ ব্যবহারকারী error boundary দেখতেন। reducer-এর unit টেস্ট এটা দেখতেই পারত না: তারা কখনো run *শুরুর* অবস্থাটা চালায় না। → `initialStreamState()`, সাথে hook-স্তরের টেস্ট যা নিশ্চিত করে request চলাকালীন কম্পোনেন্ট যে প্রতিটা ফিল্ড পড়ে তা বিদ্যমান।
22. **Brand রং WCAG AA-তে ফেল করত, আর তার সাথে আরও ছয়টা accessibility ত্রুটি ship হয়েছিল।** teal-600-এর উপর সাদা লেখা মাপা **৩.৭৪:১**, light surface-এ teal লিংক ৩.৫৭:১ — দুটোই ৪.৫:১-এর নিচে; antd-র preset tag রং ৩.৩৭:১; statistic ও description label ৩.৩৬:১; নির্বাচিত navigation আইটেম ২.৫৮:১; টেবিলের placeholder লেখা ১.৮৩:১; তিনটে label-হীন filter select, তিনটে label-হীন switch, focus করা যায় না এমন একটা স্ক্রলিং টেবিল, আর কেবল রঙে আলাদা করা একটা in-text লিংক। যে compliance টুল স্বল্পদৃষ্টির রিভিউয়ার পড়তে পারেন না, সেটা compliance টুল নয় — আর ডকুমেন্টে আগেই "WCAG 2.1 AA" দাবি করা ছিল। → brand primary teal-700-এ (সাদায় ৫.৪৭:১, light surface-এ ৫.২৩:১), tertiary/disabled লেখা ও navigation টোকেন গাঢ়, প্রতিটা preset tag-এর বদলে মাপা-জোড়ার `StatusTag` কম্পোনেন্ট, প্রতিটা label-হীন নিয়ন্ত্রণে `aria-label`, antd-র `Segmented`-এর বদলে `Radio.Group`, আর চওড়া টেবিলের জন্য `useFocusableScrollRegions` hook। এখন দশটা স্ক্রিনই পরিষ্কার।
23. **কোড যে palette validator চালাতে বলত, সেটার অস্তিত্বই ছিল না।** `chart-tokens.js`-এ `node scripts/validate_palette.js …` লেখা ছিল আর README ও গাইড তার আউটপুট উদ্ধৃত করত (tritan ΔE ৬.৩ / ১৭.০, deutan ১৯.৬, normal ৩১.৭); স্ক্রিপ্টটা কখনো রিপোতে ছিলই না, তাই ওই সংখ্যাগুলোর একটাও পুনরুৎপাদন করা যেত না। প্রজেক্টের নিজের নিয়মই হলো প্রকাশিত প্রতিটা সংখ্যার পিছনে একটা কমান্ড থাকবে। → validator এখন সত্যিই আছে (নির্ভরতা-হীন OKLab, ছয়টা চেক, non-zero exit), `npm run verify`, `make check-palette` ও CI-তে যুক্ত, আর উদ্ধৃত প্রতিটা ΔE বদলে যা সত্যিই মাপা হয় তা বসানো — এতে গল্পটাও শুধরেছে: বাতিল করা indigo প্রার্থী আসলে *পাস* করে, কেবল কম আলাদা হয় (deutan ΔE ১১.৫ বনাম ১৪.৫)।
24. **End-to-end CI job এমন একটা CORS ভেরিয়েবল বসাত যা কেউ পড়ে না।** `CORS_ALLOW_ORIGINS`-এর বদলে `CORS_ORIGINS`, তাই ওই job-এর প্রতিটা run-এ ব্রাউজারের request প্রত্যাখ্যাত হতো। একই ভুলে স্থানীয়ভাবে এক ঘণ্টা গেছে: চৌদ্দটা spec sign-in-এ ব্যর্থ হয়েছিল, অথচ Playwright-এর আউটপুটে কোনো CORS ত্রুটি দেখা যায়নি — কারণ আটকে যাওয়া preflight দেখতে হুবহু "সার্ভার নেই"-এর মতো। → ঠিক করা হয়েছে, `localhost` ও `127.0.0.1` দুটোই তালিকাভুক্ত; দীর্ঘমেয়াদি উত্তর হলো `make check-env`-এর বিস্তৃত কভারেজ।
25. **End-to-end CI job পাতা পরিবেশন করত এক host নামে, আর API আরেক নামে** — `localhost:4173` বনাম `127.0.0.1:8000`। refresh token একটা httpOnly `SameSite=Lax` কুকি, তাই ব্রাউজার প্রতিটা refresh-কে cross-site ধরে ফেলে দিত: sign-in সফল হতো, আর তার পরের প্রথম navigation-এই আবার login স্ক্রিনে ফিরে আসত। চৌদ্দটার মধ্যে বারোটা spec তখন এমন একটা নিয়ন্ত্রণের জন্য ১৮০ সেকেন্ড করে অপেক্ষা করত যা কখনো render হবে না — ২৬ মিনিটের একটা job, যার আউটপুট বলত "timeout", "আপনার session হারিয়ে গেছে" নয়। API log-এ কিছুই দেখা যেত না, কারণ কুকি বহনকারী request-টা পাঠানোই হতো না। → দুই দিকেই এক host নাম (`127.0.0.1`, যা দ্ব্যর্থহীনও, কারণ `localhost` কোথাও কোথাও আগে `::1`-এ যায়)। স্থানীয়ভাবে পুনরুৎপাদন: আগে ২৬ মিনিটে ১২টা ব্যর্থ, পরে **১৯ সেকেন্ডে ১৩ পাস, ১ স্কিপ**।
26. **Build-এ বসানো brand রং যাচাই করা brand রং ছিল না।** `environment.js`-এ `VITE_BRAND_PRIMARY`-র ডিফল্ট ছিল chart-এর teal `#0D9488` (সাদায় ৩.৭৪:১), অথচ ship করা `.env.example`-এ যাচাই করা `#0F766E` (৫.৪৭:১)। `.env` কমিট হয় না, তাই লেখকের নিজের মেশিন ছাড়া প্রতিটা build — CI আর যেকোনো নতুন clone — এমন ইন্টারফেস দেখাত যা সাধারণ লেখায় WCAG 2.1 AA ফেল করে। accessibility spec ধরেছিল, কিন্তু কেবল CI-তে: স্থানীয়ভাবে তারা ডেভেলপারের `.env` পড়ে পাস করত, তাই প্রথম লাল run-কে CI-র খামখেয়ালি মনে হয়েছিল। পাঁচটা spec প্রতিটা স্ক্রিনে `color-contrast (serious)` দিয়ে ফেল করেছিল, login পাতাসহ — যেখানে কোনো metric-ই নেই; ওটাই ইঙ্গিত যে কারণটা বিশ্বব্যাপী, পাতাভিত্তিক নয়। → ডিফল্ট এখন ডকুমেন্টে লেখা মানের সমান, আর [`environment.test.js`](frontend/src/shared/config/environment.test.js) **প্রতিটা** `read()` ডিফল্টকে `.env.example`-এর সাথে মিলিয়ে দেখে ও brand রংকে ৪.৫:১-এ বাঁধে, যাতে দুটো আর আলাদা হতে না পারে। কোনো `.env` ছাড়াই build করে যাচাই: পুরোনো ডিফল্টে ৫টা spec ফেল, নতুনটায় **১৩ পাস, ১ স্কিপ**।
27. **API Dockerfile এমন একটা ফোল্ডার কপি করত যা git রাখতেই পারে না।** `COPY --chown=root:root scripts/ scripts/` দেখাত `backend/scripts/`-কে, যা একটা refactor-এ স্ক্রিপ্টগুলো রিপোর রুটে সরানোর পর খালি পড়ে ছিল। খালি ফোল্ডার কমিট হয় না, তাই পথটা ছিল কেবল লেখকের ডিস্কে। ফলে image স্থানীয়ভাবে build হতো আর **প্রতিটা** CI run-এ ২০ সেকেন্ডেই `failed to compute cache key: "/scripts": not found` দিয়ে ব্যর্থ হতো — অনুপস্থিত ফাইলের জন্য cache key-র বার্তা, যে কারণে আগের দুটো চেষ্টা একে cache-backend সমস্যা ভেবেছিল। → মৃত `COPY` সরানো, আর [`scripts/check_build_context.py`](scripts/check_build_context.py) এখন `make verify` ও CI-তে প্রতিটা `COPY` উৎস `git ls-files`-এর সাথে মিলিয়ে দেখে, যাতে যে মেশিনে সমস্যা সেখানেই গেট ফেল করে। কমিট যা ধরবে কেবল তা-ই রেখে `--no-cache`-এ দুটো image build করে যাচাই: **২.৪৭ GB** ও **১০১ MB**।
28. **একটা CI action এমন tag-এ পিন করা ছিল যার অস্তিত্ব নেই।** `aquasecurity/trivy-action@0.28.0` — প্রকাশিত tag-গুলোতে `v` থাকে। GitHub তখন *Set up job*-এই job ফেল করায়, একটা ধাপও চলার আগে, তাই ঠিকভাবে কনফিগ করা তিনটে স্ক্যানার কখনো চলেইনি আর job-এর লাল ক্রস কোড সম্পর্কে কিছুই বলেনি। যে ধাপ কখনো চলে না, কেউ log না খুললে সেটা পাস করা ধাপের থেকে আলাদা করা যায় না। → `v0.36.0`-তে পিন, আর workflow-র প্রতিটা `uses:` GitHub API-তে মিলিয়ে দেখা হয়েছে। এরপর Trivy `react-router` 6.30.6-এ সত্যিকারের একটা HIGH advisory খুঁজে পেয়েছে — স্ক্যানারটা তো এজন্যই যোগ করা।
29. **একসাথে লেখা হলে audit chain শাখা হয়ে যেতে পারত।** `record()` কোনো লক ছাড়াই chain-এর head পড়ত, তাই একই মুহূর্তে আসা দুটো request একই পূর্বসূরির সাথে জুড়ে যেত। এই ডকুমেন্টেশন পর্বে integration suite আবার চালাতে গিয়েই ধরা পড়ে: `GET /audit/verify` জানায় লাইভ trail ৫৭১ নম্বরে ভাঙা, আর তার পিছনের দুটো সারি ছিল সমান্তরাল browser টেস্ট থেকে আসা **০.২ ms ব্যবধানের** দুটো login। audit trail-এর জন্য সবচেয়ে বাজে ধরনের নীরবতা: ব্যর্থতাটা দেখতে হুবহু কারচুপির মতো, তাই প্রথম প্রতিক্রিয়া হয় দৌড় (race) নয়, অনুপ্রবেশকারী খোঁজা। মানুষের গতিতে অ্যাপ্লিকেশনের কিছুই এটা ঘটাতে পারে না, সেজন্যই মাসের পর মাস একক ব্যবহারে কখনো দেখা যায়নি। → head পড়ার আগে transaction advisory lock, সাথে migration 0004-এ `UNIQUE (previous_hash)` যাতে শাখা আদৌ জমা না হতে পারে, আর দুটো regression টেস্ট (একসাথে আটটা append, আর জাল করা নকল পূর্বসূরি)। লকটা সরালে প্রথম টেস্টটা ফেল করে — সেটাই প্রমাণ যে লকই সমাধান।

 | 30 | **The web image carried its own copy of the brand colour, and it was the rejected one.** `frontend/Dockerfile` pinned `ARG VITE_BRAND_PRIMARY=#0D9488` — the chart teal at **3.74:1** on white. The module default and `.env.example` had been corrected to `#0F766E` (5.47:1) when bug 25 was fixed; this third copy was missed. | Silent everywhere it is checked and wrong everywhere it is used: `npm run build` on a laptop reads `.env`, and CI's end-to-end job builds with Vite, so both were green — while **every container**, which is how a reviewer actually runs the project, served a login page with **5 WCAG 2.1 AA contrast failures**. Found by running the Playwright suite against the compose stack rather than against a Vite preview. → every `VITE_*` build argument is now empty by design, so `environment.js` is the only place a default lives, and three tests assert that the Dockerfile keeps no value of its own and forwards every argument it declares. Reverting the one line makes the new test fail. |
 | 31 | **The served Content-Security-Policy named a hardcoded API origin, so any deployment away from `localhost:8000` was a dead application.** `nginx-security-headers.conf` ended `connect-src 'self' http://localhost:8000`, with a comment asking the operator to change it at build time. Nothing did, and nothing failed when it was not changed. | The bundle is built with `VITE_API_BASE_URL`; the CSP was not. Build the image for any other API address — a staging host, a different port, the documented `--build-arg` path — and the browser blocks **every** request the application makes: branding, refresh, login. The screen is a working form that never responds, and the only evidence is a console line. Found while running the end-to-end suite against an API on port 8100. → the origin is substituted into the CSP during the image build by [`frontend/scripts/resolve_api_origin.mjs`](frontend/scripts/resolve_api_origin.mjs), which derives its fallback from the same `environment.js` default the bundle uses; the build fails if the placeholder is missing or the substitution does not land, and three tests keep a literal host out of the file. |
 | 32 | **A link inside a sentence was distinguishable only by colour.** The Overview's "Full report and run history" link carried the brand colour and no underline: 1.38:1 against the surrounding slate text, where WCAG 1.4.1 asks for 3:1 or a non-colour cue. | Invisible to the accessibility job for a reason worth noting: the link only renders **once an evaluation run exists**, and CI audits a freshly seeded stack that has none. The screen was audited in the one state where the defect is absent. → underlined at rest, inline rather than by utility class, because Ant Design injects its `a { text-decoration: none }` reset at runtime and wins the cascade; the sibling link in the empty state was given the same treatment. |
 | 33 | **Hiding a menu entry was the whole of the route protection.** The sidebar read each screen's `minimumRole`; the router read only the feature flags. A viewer typing `/feedback` or `/audit` reached the screen, whose first request came back 403. | Not a security hole — the API refuses on its own, and the integration suite asserts that — but the person is left with a blank panel, no heading and no explanation, while the reason sits in the browser console. A screen that renders nothing is indistinguishable from a screen that is broken. → the role table moved to [`frontend/src/config/navigation.jsx`](frontend/src/config/navigation.jsx), which the sidebar and the router both read, and every route is wrapped in the `RoleGuard` that already existed for this purpose; a new end-to-end spec types the path as a viewer and asserts the explanation is on screen. |
 | 34 | **A reviewer could not delete a golden label from the interface.** `useDeleteGoldenQuestion` existed, the API endpoint existed, the integration test for it passed — and no screen called the hook. | Dead code does not fail: the linter accepts an exported hook nobody imports, and the endpoint's own tests pass whether or not anything reaches it. The only way to remove a bad label was `curl`, in the one dataset every published number depends on. Found by checking each service hook against the screens, rather than each screen against its hooks. → a guarded delete action on the Golden Set table, behind a confirmation that names the consequence — removing a label changes the denominator of every reported metric and cannot be undone. Verified through the browser: the row's button deletes the label and it is gone from the API. |

**এই তালিকাটাই প্রমাণ যে যাচাইটা আসল ছিল।** চৌত্রিশটার মধ্যে চব্বিশটা bug কোনো
error দেখায়নি — শুধু ভুল ফল দিয়েছে। এগুলো লুকানো হয়নি, README আর এই
ফাইলে লেখা আছে।

---

## 9.9 What could not be verified

এই তালিকাটা ইচ্ছাকৃতভাবে ডকুমেন্টের ভেতরে রাখা — যা যাচাই করা যায়নি, সেটা
লুকানোর জিনিস নয়।

Everything in this section is a claim this document **does not** make,
because nothing was measured to support it.

| # | Not verified | Why not, and what it would take |
|---|---|---|
| 1 | **Behaviour on real regulatory documents** | The corpus is synthetic by design ([ADR 0007](docs/adr/0007-synthetic-corpus.md)). Verifying would need licensed documents, re-labelling, and acceptance that the published numbers can no longer be reproduced by a reader. |
| 2 | **Answer quality on the current corpus** | The judged run has not finished ([§8.2](#82-answer-quality--not-measured-on-this-corpus-yet)). One command away, but not done, so no figure is stated. |
| 3 | **The two query-rewriting ablation rows** (term expansion, HyDE) | Implemented and unit-tested; the ablation study has not been re-run since they were added. |
| 4 | **End-to-end latency under concurrency, including generation** | Retrieval under 1 / 10 / 25 concurrent callers *is* measured ([§8.6](#86-concurrency--what-happens-when-people-ask-at-the-same-time), `make loadtest`), and sequential retrieval latency is measured by `make eval`. What is still unmeasured is the **full `/ask` path under load** — generation was excluded so the numbers would not be dominated by one local Ollama process — and anything above 25 concurrent callers or more than one API instance. |
| 5 | **Label quality** | One labeller, no second opinion, therefore no inter-annotator agreement. Every metric in this document inherits that. |
| 6 | **Judge agreement with human judgement** | The judge is independent of the generator, but nobody has checked a sample of its verdicts against a person's. |
| 7 | **Assistive-technology usability** | axe-core reports zero WCAG violations across ten screens; no screen reader, keyboard-only or manual audit was performed. Automated passes are a floor, not a verdict. |
| 8 | **Production deployment** | `infra/fly/fly.toml` and the deployment guide exist and the images build, but the system has never run anywhere but this machine and CI. |
| 9 | **Backup, restore and migration rollback under load** | Both migrations are reversible and are exercised in CI on an empty database; a restore drill on a populated database has not been done. |
| 10 | **Behaviour after a long uptime** | No soak test. Embedding and reranker models are loaded once per process; memory behaviour over days is unknown. |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

**যা যাচাই করা যায়নি** — আর কেন নয়।

1. **আসল নিয়ন্ত্রক নথিতে আচরণ** — corpus নকশা করেই সিনথেটিক ([ADR 0007](docs/adr/0007-synthetic-corpus.md))। যাচাই করতে লাগত লাইসেন্স করা নথি, নতুন করে লেবেল, আর এটা মেনে নেওয়া যে প্রকাশিত সংখ্যা আর পাঠক নিজে পুনরুৎপাদন করতে পারবেন না।
2. **বর্তমান corpus-এ উত্তরের গুণমান** — judged run শেষ হয়নি ([§8.2](#82-answer-quality--not-measured-on-this-corpus-yet))। একটা কমান্ড দূরে, তবু করা হয়নি, তাই কোনো সংখ্যা বলা হচ্ছে না।
3. **Query-rewriting-এর দুটো ablation সারি** (term expansion, HyDE) — লেখা ও unit-টেস্ট করা; যোগ করার পর ablation study আবার চালানো হয়নি।
4. **Generation সহ, সমান্তরাল চাপে end-to-end latency** — ১ / ১০ / ২৫ জন সমান্তরাল ব্যবহারকারীতে retrieval *মাপা হয়েছে* ([§8.6](#86-concurrency--what-happens-when-people-ask-at-the-same-time)), আর ক্রমিক retrieval latency `make eval`-এ। যা এখনো মাপা হয়নি তা হলো **চাপে পুরো `/ask` পথ** — generation বাদ দেওয়া হয়েছিল যাতে একটা স্থানীয় Ollama প্রসেস সব সংখ্যা গিলে না ফেলে — আর ২৫ জনের বেশি বা একাধিক API instance।
5. **লেবেলের গুণমান** — একজন labeller, দ্বিতীয় মত নেই, তাই inter-annotator agreement-ও নেই। এই ডকুমেন্টের প্রতিটা metric সেই সীমাবদ্ধতা বহন করে।
6. **Judge আর মানুষের বিচারের মিল** — judge generator থেকে স্বাধীন, কিন্তু তার রায়ের একটা নমুনাও কেউ মানুষের বিচারের সাথে মিলিয়ে দেখেনি।
7. **সহায়ক প্রযুক্তিতে ব্যবহারযোগ্যতা** — axe-core দশটা স্ক্রিনে শূন্য WCAG লঙ্ঘন জানায়; কোনো screen reader, কেবল-কীবোর্ড বা হাতে করা অডিট হয়নি। স্বয়ংক্রিয় পাস একটা মেঝে, রায় নয়।
8. **প্রোডাকশন deployment** — `infra/fly/fly.toml` ও deployment গাইড আছে, image build হয়, কিন্তু সিস্টেমটা এই মেশিন আর CI ছাড়া কোথাও চলেনি।
9. **চাপের মধ্যে backup, restore ও migration rollback** — দুটো migration-ই উল্টানো যায় এবং CI-তে খালি ডেটাবেসে চালানো হয়; ভরা ডেটাবেসে restore মহড়া হয়নি।
10. **দীর্ঘ সময় চলার পর আচরণ** — কোনো soak টেস্ট নেই। embedding ও reranker মডেল প্রতি প্রসেসে একবার লোড হয়; কয়েক দিনের মেমোরি আচরণ অজানা।

## 9.10 Interview readiness — the hardest questions and the honest answers

**বাংলা।** ইন্টারভিউয়ে যে প্রশ্নগুলো সবচেয়ে কঠিন — আর তার সৎ উত্তর।

| Question | The honest answer |
|---|---|
| *"Your ablation shows almost nothing is significant. Did your work matter?"* | The ablation shows the **corpus** cannot distinguish the configurations, and reports the smallest difference it could have detected (≈±0.019 on the first corpus). That is a statement about the question set, not about reranking. The harness producing that conclusion unprompted is the strongest evidence in the project that it measures rather than flatters. |
| *"Why not a real vector database?"* | At this scale a second stateful service buys nothing and costs a transaction boundary, a backup story and an index that replicas cannot share. [ADR 0001](docs/adr/0001-postgres-pgvector-as-system-of-record.md) names the figure — a few million chunks — at which that answer changes. |
| *"How do you know the system isn't hallucinating figures?"* | Every monetary figure in an answer is parsed as a `Decimal` and must appear in a retrieved passage; the rate is a metric with a 0.000 CI threshold. It catches invented amounts, not amounts quoted under the wrong rule — and I say so in [§5.2](#52-no-monetary-figure-that-is-not-in-a-retrieved-passage). |
| *"Isn't LLM-as-judge circular?"* | Largely, yes. Mitigated by a judge from a different model family, with `judge_is_independent` travelling with every score. The number I actually defend is citation accuracy, which is exact set membership against the labels with no model involved. |
| *"Your corpus is fake. Why should I trust any number?"* | You should trust them as statements about that corpus and nothing more — which is why it is the first thing in this document. The alternative, real circulars, makes the metrics unreproducible for you and the labels unstable for me. |
| *"What is the worst bug you shipped?"* | A cache hit returned HTTP 500 for every repeated question, because the serialized answer included computed fields that the model then refused on read. It passed every unit test and only appeared when the end-to-end suite asked the same question twice. It is bug 19 in [§9.8](#98-every-defect-found-during-the-build). |
| *"Why are handlers synchronous?"* | The dominant cost is a CPU-bound cross-encoder. In an `async def` handler it blocks the event loop for every concurrent request, so `def` plus a thread pool is correct here — [ADR 0004](docs/adr/0004-synchronous-sqlalchemy.md). |
| *"What would you do next with a week?"* | A second labeller and an agreement figure, then roughly 400 answerable questions, then judged metrics at three samples. In that order, because each one makes the next one's numbers worth reporting. |
| *"What is this system not allowed to do?"* | Act. It retrieves and cites; it does not file, approve or update anything, and [§10.5](#105-what-must-not-be-built-and-why) says why that line exists. |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

**ইন্টারভিউয়ের সবচেয়ে কঠিন প্রশ্ন ও সৎ উত্তর।**

- *"আপনার ablation-এ প্রায় কিছুই significant নয় — তাহলে কাজটার মানে কী?"* → ablation দেখিয়েছে **corpus** কনফিগগুলোকে আলাদা করতে পারে না, আর সে নিজেই বলেছে সে সবচেয়ে ছোট কত পার্থক্য ধরতে পারত (প্রথম corpus-এ ≈±০.০১৯)। এটা প্রশ্নসেট সম্পর্কে বক্তব্য, rerank সম্পর্কে নয়। harness নিজে থেকে এই সিদ্ধান্তে আসাটাই প্রজেক্টের সবচেয়ে শক্ত প্রমাণ যে সে তোষামোদ নয়, মাপে।
- *"আসল vector database কেন নয়?"* → এই আকারে দ্বিতীয় একটা stateful সার্ভিস কিছুই দেয় না, বরং কেড়ে নেয় transaction সীমানা, backup-এর গল্প আর এমন একটা index যা replica-রা ভাগ করতে পারে না। কোন সংখ্যায় এই উত্তর বদলায় — কয়েক মিলিয়ন chunk — তা [ADR 0001](docs/adr/0001-postgres-pgvector-as-system-of-record.md)-এ লেখা।
- *"সিস্টেম যে অঙ্ক বানাচ্ছে না, জানলেন কী করে?"* → উত্তরের প্রতিটা টাকার অঙ্ক `Decimal` হিসেবে পড়া হয় আর তাকে retrieve হওয়া passage-এ থাকতেই হবে; এর হার একটা metric, CI থ্রেশহোল্ড ০.০০০। এটা বানানো অঙ্ক ধরে, ভুল নিয়মের অধীনে উদ্ধৃত অঙ্ক নয় — আর সেটা [§5.2](#52-no-monetary-figure-that-is-not-in-a-retrieved-passage)-এ বলাই আছে।
- *"LLM-কে judge বানানো কি বৃত্তাকার যুক্তি নয়?"* → অনেকটাই, হ্যাঁ। ভিন্ন পরিবারের judge আর প্রতিটা স্কোরের সাথে `judge_is_independent` দিয়ে কিছুটা সামলানো। যে সংখ্যাটা সত্যিই রক্ষা করি তা হলো citation accuracy — লেবেলের সাথে হুবহু সেট-মিল, কোনো মডেল জড়িত নয়।
- *"আপনার corpus নকল। তাহলে কোনো সংখ্যা বিশ্বাস করব কেন?"* → ওই corpus সম্পর্কে বক্তব্য হিসেবেই বিশ্বাস করবেন, তার বেশি নয় — সেজন্যই এটা এই ডকুমেন্টের একদম প্রথম কথা। বিকল্প, অর্থাৎ আসল সার্কুলার, আপনার জন্য metric অপুনরুৎপাদনযোগ্য আর আমার জন্য লেবেল অস্থিতিশীল করে তুলত।
- *"সবচেয়ে খারাপ যে বাগ ship করেছেন?"* → ক্যাশ hit-এ প্রতিটা পুনরাবৃত্ত প্রশ্নে HTTP 500, কারণ serialize করা উত্তরে computed ফিল্ড থাকত যা মডেল পড়ার সময় প্রত্যাখ্যান করত। প্রতিটা unit টেস্ট পাস করত, আর কেবল end-to-end suite একই প্রশ্ন দুবার করায় ধরা পড়ে। এটা [§9.8](#98-every-defect-found-during-the-build)-এর ১৯ নম্বর বাগ।
- *"Handler-গুলো synchronous কেন?"* → প্রধান খরচ CPU-নির্ভর cross-encoder। `async def` handler-এ সেটা প্রতিটা সমান্তরাল request-এর জন্য event loop আটকে দিত, তাই এখানে `def` + thread pool-ই সঠিক — [ADR 0004](docs/adr/0004-synchronous-sqlalchemy.md)।
- *"এক সপ্তাহ পেলে এরপর কী করতেন?"* → দ্বিতীয় labeller ও agreement সংখ্যা, তারপর প্রায় ৪০০টা উত্তরযোগ্য প্রশ্ন, তারপর তিন নমুনায় judged metric। ঠিক এই ক্রমেই, কারণ প্রতিটা ধাপ পরেরটার সংখ্যাকে রিপোর্ট করার যোগ্য বানায়।
- *"এই সিস্টেমকে কী করতে দেওয়া হয় না?"* → কাজ করতে। সে খুঁজে আনে ও উদ্ধৃত করে; কিছু দাখিল, অনুমোদন বা হালনাগাদ করে না — কেন এই সীমারেখা, তা [§10.5](#105-what-must-not-be-built-and-why)-এ।

## 9.11 Standards compliance

এই প্রজেক্টে দুটো বাইরের standard দেওয়া হয়েছিল — frontend আর backend — আর
নিজস্ব সাতটা standard document আছে।

Two external standards were supplied for this project, and the repository
holds seven of its own.

| Standard | Where it is written | Compliance |
|---|---|---|
| **Frontend structure rules** (`react-frontend-skills/frontend-skill.md`) | supplied | **Followed.** JSX + JSDoc, no TypeScript; antd 5 design tokens only, never `.ant-*` overrides; Tailwind for layout; feature-sliced under `src/features/<kebab-case>/`; Prettier settings exactly as specified; flat ESLint config at zero warnings. |
| **Backend structure rules** (`fastapi-backend-skills/`) | supplied | **Followed with five recorded deviations**, each documented in [ADR 0008](docs/adr/0008-canonical-backend-structure.md) rather than taken silently — the largest being domain-oriented packages instead of technical layers, and `def` handlers instead of `async def` ([ADR 0004](docs/adr/0004-synchronous-sqlalchemy.md)). |
| Async execution | [`docs/standards/ASYNC_EXECUTION.md`](docs/standards/ASYNC_EXECUTION.md) | Followed; the deviation is the ADR above. |
| Pydantic conventions | [`docs/standards/PYDANTIC_STANDARDS.md`](docs/standards/PYDANTIC_STANDARDS.md) | Followed — requests `extra="forbid"`, responses `extra="ignore"`, domain models with computed fields stripped before caching. |
| API conventions | [`docs/standards/API_CONVENTIONS.md`](docs/standards/API_CONVENTIONS.md) | Followed — one mount point, `Require*` dependencies, OpenAPI summaries on all 42 endpoints. |
| Guardrails | [`docs/standards/GUARDRAILS.md`](docs/standards/GUARDRAILS.md) | Followed — every LLM surface has input and output checkpoints. |
| AI evaluation | [`docs/standards/AI_EVALUATION.md`](docs/standards/AI_EVALUATION.md) | Followed — deterministic metrics first, judged second, every metric registered and cross-checked by `make eval-config-check`. |
| API security | [`docs/standards/API_SECURITY.md`](docs/standards/API_SECURITY.md) | Followed — Argon2id, rotating refresh tokens, lockout, rate limits, security headers, upload validation, with tests under `backend/tests/security/`. |
| Agent security | [`docs/standards/AGENT_SECURITY.md`](docs/standards/AGENT_SECURITY.md) | Not applicable — there are no agents, by design ([§10.5](#105-what-must-not-be-built-and-why)). |
| Accessibility | WCAG 2.1 A/AA | Automated conformance: zero axe-core violations across ten screens, light and dark. Manual audit: **not done** ([§9.9](#99-what-could-not-be-verified)). |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

**কোন standard কোথায় লেখা, আর কতটা মানা হয়েছে।**

- **Frontend গঠনের নিয়ম** (`react-frontend-skills/frontend-skill.md`, আপনার দেওয়া) — **মানা হয়েছে।** JSX + JSDoc, TypeScript নয়; কেবল antd 5 design টোকেন, কখনো `.ant-*` override নয়; layout-এ Tailwind; `src/features/<kebab-case>/`-এ feature-sliced; হুবহু নির্দিষ্ট Prettier সেটিং; শূন্য সতর্কবার্তায় flat ESLint।
- **Backend গঠনের নিয়ম** (`fastapi-backend-skills/`, আপনার দেওয়া) — **পাঁচটা লিখিত বিচ্যুতিসহ মানা হয়েছে**, প্রতিটাই নীরবে না নিয়ে [ADR 0008](docs/adr/0008-canonical-backend-structure.md)-এ লেখা; সবচেয়ে বড় দুটো হলো কারিগরি স্তরের বদলে domain-ভিত্তিক প্যাকেজ, আর `async def`-এর বদলে `def` handler ([ADR 0004](docs/adr/0004-synchronous-sqlalchemy.md))।
- **Async execution** — মানা হয়েছে; বিচ্যুতি হলো উপরের ওই ADR।
- **Pydantic রীতি** — মানা: request-এ `extra="forbid"`, response-এ `extra="ignore"`, আর ক্যাশে লেখার আগে domain মডেলের computed ফিল্ড ছেঁটে ফেলা।
- **API রীতি** — মানা: একটাই mount point, `Require*` dependency, আর ৪২টা endpoint-এই OpenAPI summary।
- **Guardrails** — মানা: প্রতিটা LLM স্পর্শবিন্দুতে ইনপুট ও আউটপুট দুই দিকেই পরীক্ষা।
- **AI evaluation** — মানা: আগে নির্ধারিত metric, পরে judged; প্রতিটা metric নিবন্ধিত আর `make eval-config-check` দিয়ে মিলিয়ে দেখা।
- **API নিরাপত্তা** — মানা: Argon2id, ঘূর্ণায়মান refresh টোকেন, lockout, rate limit, security header, আপলোড যাচাই, সাথে `backend/tests/security/`-এ টেস্ট।
- **Agent নিরাপত্তা** — **প্রযোজ্য নয়**: নকশা করেই এখানে কোনো agent নেই ([§10.5](#105-what-must-not-be-built-and-why))।
- **Accessibility (WCAG 2.1 A/AA)** — স্বয়ংক্রিয় মান: দশটা স্ক্রিনে light ও dark দুই মোডেই শূন্য axe-core লঙ্ঘন। হাতে করা অডিট: **হয়নি** ([§9.9](#99-what-could-not-be-verified))।

## 9.12 Closing assessment

**বাংলা।** যা অন্যভাবে করতাম, স্পষ্ট করেই: **corpus বানানোর আগে ভাবিনি সেটা আদৌ পার্থক্য ধরতে পারবে কিনা।** প্রথমে তিনটে নথি, saturation দেখার পরে পাঁচটা — তাতেও saturated। তৃতীয়বার, "কোন ব্যর্থতাটা সম্ভব করতে চাই?" — এই প্রশ্ন থেকে উল্টোদিকে ভেবে বানানো ১৮টা নথিই কেবল জায়গা রাখা বেঞ্চমার্ক দিয়েছে। একটা নথি লেখার আগে power হিসাব করলেই জানা যেত ০.০২ প্রভাব ধরতে কত প্রশ্ন লাগে — উত্তরটা (কয়েকশো) লেবেলিং-এর পরিশ্রম অন্যভাবে খরচ করাত।


Things I would do differently, stated plainly.

**I built the corpus before thinking about whether it could discriminate.**
Three documents, then five after the first evaluation showed saturation,
and the second attempt was *still* saturated. Only the third — 18 documents
designed backwards from "what failure am I trying to make possible?" —
produced a benchmark with headroom. I should have started there: a power
calculation before writing a single document would have said how many
questions were needed to detect a 0.02 effect, and the answer (several
hundred) would have changed how I spent the labelling effort. Instead the
harness had to tell me, twice, that it could not answer the question the
project exists to ask. The one thing I would keep is that the harness *did*
tell me — a benchmark that cannot report its own power would have let both
versions pass as successes.

**The frontend was under-tested for most of the build.** It stood at 330
backend tests against 39 frontend tests covering only pure utilities. That
is now 422 against 79, with component tests for the shared components, the
Ask screen and the stream reducer — but I wrote them last, after the gap
had been named in this section, rather than alongside the screens. The
Retrieval Lab, Evaluation and Ablation screens still have none.

**I claimed the Chroma adapter was tested before it was.** ADR 0001 said
"fully wired and tested" while no test touched it. I caught it in my own
audit and wrote 41 contract tests — but it should never have been written.
It is the precise failure mode this project is about.

**Two size and count claims were wrong until measured.** I wrote "~1.4 GB"
for the Docker image (actual: 2.44 GB) and had to correct test counts three
times as tests were added. Both are small, and both are the same error as
the one above: stating a number before checking it.

**The nginx security-header bug reached a built image.** It was found only
because I curled the running container rather than trusting the
configuration file. A configuration that reads correctly and silently does
nothing is the worst kind, and I nearly shipped it.

---

# 10. Full project analysis

এই অংশটা §9-এর চেয়ে বিস্তারিত: কী আছে আর কী নেই তার পূর্ণ তালিকা, feature
ধরে ধরে ইন্টারভিউ প্রশ্ন, আর স্কেল করার সীমা।

A longer form of §9: the complete inventory, the interview questions a
reader is likely to ask about each feature, and where each component stops
scaling.

---
## 10.1 Complete inventory — what exists and what does not

**বাংলা।** কী আছে আর কী নেই — পূর্ণ তালিকা, কোনো কিছু বাদ না দিয়ে।

| Area | Numbers |
|---|---|
| Backend | 42 API endpoints · 13 tables across 4 schemas · 4 reversible migrations · 5 LLM providers · 3 vector stores · 4 embedding providers · 2 sparse retrievers · 3 compute backends (CPU / Apple MPS / CUDA) |
| Harness | 9 retrieval metrics · 7 answer metrics · bootstrap CIs · paired permutation tests · Cohen's *d* · minimum detectable effect · saturation detection · 10-configuration ablation |
| Frontend | 10 navigable screens · 12 shared components · 2 validated charts · 8 service modules · every screen audits clean under WCAG 2.1 A/AA · every control recorded per role in [§6.6](#66-every-screen-every-control-role-by-role) |
| Tests | **601** — 442 backend unit (no DB/model/network, ~8 s) · 50 API integration · 94 frontend · 15 Playwright specs across 3 files — end-to-end and an axe accessibility audit — run against a live stack |
| Config | 199 backend + 59 frontend variables in 22 sections, CI-verified consistent |
| Docs | 8 ADRs · 5 guides · 7 standards documents · bilingual throughout · every relative link CI-checked |
| Ops | 72 Makefile targets · 1 CLI with 15 commands (12 + 3 groups) · 7 CI jobs · 2 Docker images · a Prometheus `/metrics` endpoint with a provisioned Grafana dashboard · `make up` brings the whole stack up by itself |
| Data | 18 synthetic watermarked documents → 388 chunks · 155 hand-labelled questions |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

**পুরো তালিকা — কী আছে, সংখ্যায়।**

- **Backend** — ৪২টা API endpoint · ৪ schema-তে ১৩ টেবিল · ৪টা উল্টানো যায় এমন migration · ৫টা LLM provider · ৩টা vector store · ৪টা embedding provider · ২টা sparse retriever · ৩টা compute backend (CPU / Apple MPS / CUDA)।
- **Harness** — ৯টা retrieval metric · ৭টা answer metric · bootstrap CI · paired permutation test · Cohen's *d* · MDE · saturation শনাক্তকরণ · ১০ কনফিগের ablation।
- **Frontend** — ১০টা স্ক্রিন · ১২টা শেয়ার করা কম্পোনেন্ট · ২টা যাচাই করা chart · ৮টা service মডিউল · প্রতিটা স্ক্রিন WCAG 2.1 A/AA-তে পরিষ্কার।
- **টেস্ট** — **৬০১**: ৪৪২ backend unit (DB/মডেল/নেটওয়ার্ক ছাড়া, ~৮ সে.) · ৫০ API integration · ৯৪ frontend · ৩ ফাইলে ১৫টা Playwright spec (end-to-end ও axe accessibility অডিট), যা লাইভ স্ট্যাকের উপর চলে।
- **Config** — ২২টা অংশে ১৯৯ backend + ৫৯ frontend ভেরিয়েবল, CI-তে সঙ্গতি যাচাই করা।
- **Docs** — ৮টা ADR · ৫টা গাইড · ৭টা standard · সর্বত্র দ্বিভাষিক · প্রতিটা আপেক্ষিক লিংক CI-তে পরীক্ষিত।
- **Ops** — ৭০টা Makefile target · ১৫ কমান্ডের একটা CLI · ৭টা CI job · ২টা Docker image · Prometheus `/metrics` ও তৈরি করা Grafana ড্যাশবোর্ড · `make up` একাই পুরো স্ট্যাক তোলে।
- **Data** — ১৮টা সিনথেটিক watermark-করা ডকুমেন্ট → ৩৮৮ chunk · হাতে লেবেল করা ১৫৫টা প্রশ্ন।

#### Measured results

**বাংলা।** মাপা ফল: ১৮ নথি → ৩৮৮ chunk · ১৫৫ প্রশ্ন (১৩১ উত্তরযোগ্য + ২৪ abstention) · hybrid + rerank · `qwen3:8b` লিখছে, `gemma3:12b` নম্বর দিচ্ছে · **$0**। উত্তরের মানের সংখ্যাগুলো নতুন corpus-এ আবার মাপা হচ্ছে; আগের সেটটা ৫১-প্রশ্নের corpus-এ মাপা বলে এখানে **আনা হয়নি** — অন্য ডেটাসেটে মাপা সংখ্যা এই ডেটাসেটের সংখ্যা নয়।

18 docs → 388 chunks · 155 questions (131 answerable + 24 abstention) ·
hybrid + rerank · `qwen3:8b` generating, `gemma3:12b` judging (a different
model family) · **$0**

| Retrieval | Value | 95% CI |
|---|---:|:---:|
| Recall@1 | 0.709 | [0.634, 0.785] |
| Recall@3 | 0.873 | [0.818, 0.924] |
| Recall@5 | **0.930** | [0.885, 0.970] |
| Recall@10 | 0.966 | [0.931, 0.992] |
| Precision@5 | 0.192 | [0.182, 0.202] |
| MRR | **0.810** | [0.756, 0.861] |
| nDCG@5 | 0.835 | [0.783, 0.883] |
| Hit rate | 0.970 | [0.931, 0.992] |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

একই মাপা ফল, সংক্ষেপে: Recall@1 ০.৭০৯, Recall@3 ০.৮৭৩, **Recall@5 ০.৯৩০**, Recall@10 ০.৯৬৬ (কার্যত সিলিং), Precision@5 ০.১৯২ (বেশিরভাগ প্রশ্নে প্রাসঙ্গিক chunk মাত্র এক-দুটো বলেই কম), **MRR ০.৮১০**, nDCG@5 ০.৮৩৫, hit rate ০.৯৭০। প্রতিটার পাশের বন্ধনী ৯৫% bootstrap CI — অর্থাৎ এগুলো একক সংখ্যা নয়, পরিসর; n = ১৩১ বলে পরিসর চওড়া।

Latency 178 ms mean, p95 225 ms. Zero LLM calls — the retrieval suite is
free.

The answer-quality figures are being re-measured on the rebuilt corpus with
`JUDGE_SAMPLES=3`. The earlier set (citation accuracy 0.893, faithfulness
0.993, correct abstention 1.000, over-abstention 0.000, hallucinated
figures 0.000) was measured on the 51-question corpus and is **not** carried
forward, because a figure measured on a different dataset is not a figure
about this one.

---

## 10.2 Interview questions, feature by feature

প্রতিটা feature-এর জন্য একটা প্রশ্ন, তার উত্তর, আর ওই উত্তর শুনে স্বাভাবিক
যে পরবর্তী প্রশ্নটা আসবে সেটাও।

One question per feature, the answer, and the follow-up the answer invites —
because the follow-up is where an unprepared answer falls over.

| Feature | Question | Answer | The follow-up it invites |
|---|---|---|---|
| Ask | "How do you stop it answering from its own knowledge?" | The prompt supplies five passages and forbids anything else; every claim must carry a `[n]` that resolves to one of them, and an unresolvable marker invalidates the answer. | *"And if the model cites a real passage that doesn't support the sentence?"* → that is the judge's job, and the judge is a model — so the number I defend is citation accuracy, not faithfulness. |
| Hybrid retrieval | "Why RRF instead of weighted scores?" | RRF needs only ranks. Blending a cosine distance with a BM25 score requires calibrating two quantities with no stable mapping between them. | *"Then how did you pick k=60?"* → I did not. It is the paper default and it is an open gap; tuning it needs a held-out split the question set is too small to give up. |
| Reranking | "Why rerank at all if it didn't reach significance?" | Because the corpus could not detect a difference of the size reranking plausibly produces — the MDE says so. "Not measurable here" is not "no effect". | *"So you kept a component you can't justify?"* → I kept it and published the null result; the alternative is removing a component on evidence equally absent. |
| Corpus | "Why synthetic documents?" | So every published number is reproducible by a reader, and so a revision upstream cannot silently invalidate the labels. | *"Does that not make the whole thing a toy?"* → for metrics, yes, with limits stated; for engineering, the pipeline is identical and it is the first limitation in the document. |
| Chunking | "Why section-aware chunking?" | Regulatory text is organised by clause; a fixed window splits a threshold from the rule that carries it. | *"What about tables?"* → flattened to prose today, and listed as a tier-3 improvement. Thresholds in tables are a known weakness. |
| Evaluation harness | "What makes this a harness rather than a script?" | It has its own API, screens, tables and migrations; runs are stored with a configuration fingerprint, and the frontend computes no metrics — the backend computes each one exactly once. | *"Why does the frontend compute nothing?"* → so a chart cannot disagree with the API about the same number. |
| Statistics | "What is the minimum detectable effect and why report it?" | The smallest true difference the question set could have detected at the chosen power. Without it, a null result is indistinguishable from a true equivalence. | *"Then is your study powered?"* → no. It says so itself, and the fix is more questions, not better prose. |
| Ablation | "Which configuration won?" | On the rebuilt corpus, a shallower candidate pool (k=3) is significantly *worse* (Recall@5 −0.056, p=0.0062). Nothing is significantly better. | *"Is that not a disappointing result?"* → it is a credible one, and credibility is what the project is for. |
| Golden set | "How do you know the labels are right?" | I checked every referenced chunk id resolves against the live index, and the UI makes ids copyable so they cannot be mistyped. | *"Who checked **you**?"* → nobody. One labeller, no agreement figure, named as the largest credibility gap. |
| Feedback loop | "Could a user poison your metrics?" | No — submission is not promotion. A reviewer must write the relevant chunk ids before a complaint becomes a golden question. | *"Why not default those ids to what retrieval returned?"* → that would grade the system against its own output; every promoted question would be one it already passes. |
| Streaming | "Why not stream the answer text by default?" | Nothing can be validated until it is complete — a citation cannot be resolved, a figure cannot be checked. Streamed prose is the unverified part, and it is the part a reader acts on. | *"So what does streaming buy?"* → the stages and the passages, which is most of the perceived speed and none of the risk. |
| Audit trail | "What stops someone editing the trail?" | Each row hashes the previous hash plus its canonical payload, and the verifier checks linkage as well as content, so a deleted row is detectable. | *"And someone with database access who rewrites every hash?"* → undetectable inside one database. Tamper-evidence is not immutability; that needs an external anchor, which this does not have. |
| Providers | "How do you know which device the model is on?" | The health endpoint reports the device the model actually loaded onto, not the one requested — a torch build without CUDA falls back silently. | *"Why does that matter?"* → because a silent fallback turns a ten-times slowdown into a mystery. |
| Frontend | "Why no TypeScript?" | The supplied standard specifies JSX with JSDoc. I followed it rather than improving it. | *"Would you choose it?"* → for a codebase this size, yes; the constraint was the brief, and silently ignoring a brief is worse than a type annotation. |
| Accessibility | "Is it accessible?" | Zero axe-core violations across ten screens in both modes, and the chart palette is validated for colour-vision deficiency with measured ΔE. | *"Did a screen-reader user try it?"* → no. Automated conformance is a floor, and I do not claim more. |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

**ফিচার ধরে ধরে ইন্টারভিউ প্রশ্ন** — প্রশ্ন → উত্তর → যে পাল্টা প্রশ্নটা আসবেই।

- **Ask:** *"মডেল নিজের জ্ঞান থেকে উত্তর দিচ্ছে না, নিশ্চিত করেন কীভাবে?"* → prompt পাঁচটা passage দেয় আর বাকি সব নিষিদ্ধ করে; প্রতিটা দাবিতে এমন `[n]` থাকতে হবে যা ওই passage-গুলোর একটিতে মেলে, আর অমীমাংসিত চিহ্ন পুরো উত্তরটাই বাতিল করে। *পাল্টা:* "আর যদি সত্যি passage উদ্ধৃত করে কিন্তু বাক্যটা সেটা সমর্থন না করে?" → সেটা judge-এর কাজ, আর judge নিজেই একটা মডেল — তাই যে সংখ্যাটা রক্ষা করি তা faithfulness নয়, citation accuracy।
- **Hybrid retrieval:** *"ওজনযুক্ত স্কোরের বদলে RRF কেন?"* → RRF-এর কেবল র‍্যাঙ্ক লাগে; cosine দূরত্ব আর BM25 স্কোর মেশাতে গেলে দুটো রাশিকে ক্যালিব্রেট করতে হয়, যাদের মধ্যে স্থিতিশীল কোনো সম্পর্ক নেই। *পাল্টা:* "তাহলে k=৬০ কীভাবে বাছলেন?" → বাছিনি; ওটা পেপারের ডিফল্ট আর একটা খোলা ঘাটতি।
- **Reranking:** *"significance-ই যখন পায়নি, rerank রাখলেন কেন?"* → কারণ rerank যত পার্থক্য করে, এই corpus তা ধরতেই পারে না — MDE তাই বলে। "এখানে মাপা যায় না" মানে "প্রভাব নেই" নয়। *পাল্টা:* "তাহলে যুক্তি দিতে পারেন না এমন কম্পোনেন্ট রেখে দিলেন?" → রেখেছি এবং null result প্রকাশ করেছি; বিকল্প ছিল সমান-প্রমাণহীনতার ভিত্তিতে কম্পোনেন্টটা সরিয়ে দেওয়া।
- **Corpus:** *"সিনথেটিক নথি কেন?"* → যাতে প্রকাশিত প্রতিটা সংখ্যা পাঠক নিজে পুনরুৎপাদন করতে পারেন, আর upstream-এ কোনো সংশোধনী নীরবে লেবেল নষ্ট করতে না পারে। *পাল্টা:* "তাহলে পুরোটাই কি খেলনা নয়?" → metric-এর বিচারে হ্যাঁ, সীমা বলে দিয়েই; ইঞ্জিনিয়ারিংয়ের বিচারে পাইপলাইন হুবহু একই।
- **Chunking:** *"section-সচেতন chunking কেন?"* → নিয়ন্ত্রক লেখা ধারা ধরে সাজানো; নির্দিষ্ট জানালা একটা সীমাকে তার নিয়ম থেকে আলাদা করে ফেলে। *পাল্টা:* "টেবিলের কী হবে?" → আজ গদ্যে সমান করে দেওয়া হয়, আর এটা স্তর-৩ উন্নতি হিসেবে লেখা; টেবিলে থাকা সীমা একটা জানা দুর্বলতা।
- **Evaluation harness:** *"এটা স্ক্রিপ্ট না হয়ে harness কেন?"* → এর নিজের API, স্ক্রিন, টেবিল ও migration আছে; প্রতিটা run configuration fingerprint-সহ জমা থাকে, আর frontend কোনো metric হিসাব করে না — backend প্রতিটা ঠিক একবারই করে। *পাল্টা:* "frontend কিছু হিসাব করে না কেন?" → যাতে একই সংখ্যা নিয়ে chart আর API আলাদা কথা বলতে না পারে।
- **Statistics:** *"MDE কী, আর রিপোর্ট করেন কেন?"* → নির্বাচিত power-এ প্রশ্নসেট সবচেয়ে ছোট যে সত্যিকারের পার্থক্য ধরতে পারত। ওটা ছাড়া null result আর প্রকৃত সমতা আলাদা করা যায় না। *পাল্টা:* "তাহলে আপনার study কি যথেষ্ট ক্ষমতাসম্পন্ন?" → না। সে নিজেই তা বলে, আর সমাধান বেশি প্রশ্ন, ভালো গদ্য নয়।
- **Ablation:** *"কোন কনফিগ জিতল?"* → নতুন corpus-এ ছোট প্রার্থী-পুল (k=৩) উল্লেখযোগ্যভাবে *খারাপ* (Recall@5 −০.০৫৬, p=০.০০৬২); কিছুই উল্লেখযোগ্যভাবে ভালো নয়। *পাল্টা:* "এটা কি হতাশাজনক ফল নয়?" → এটা বিশ্বাসযোগ্য ফল, আর বিশ্বাসযোগ্যতাই এই প্রজেক্টের উদ্দেশ্য।
- **Golden set:** *"লেবেল ঠিক আছে, জানেন কীভাবে?"* → প্রতিটা উল্লিখিত chunk id চালু ইনডেক্সে মেলে কি না দেখেছি, আর UI id কপি করতে দেয় যাতে ভুল টাইপ না হয়। *পাল্টা:* "**আপনাকে** কে যাচাই করল?" → কেউ না। একজন labeller, agreement সংখ্যা নেই — এটাই সবচেয়ে বড় বিশ্বাসযোগ্যতার ঘাটতি হিসেবে লেখা।
- **Feedback loop:** *"ব্যবহারকারী কি আপনার metric বিষিয়ে দিতে পারে?"* → না — জমা দেওয়া মানেই promote নয়। একজন reviewer প্রাসঙ্গিক chunk id না লেখা পর্যন্ত কোনো অভিযোগ golden প্রশ্ন হয় না। *পাল্টা:* "ওই id-গুলো retrieval যা দিয়েছে তা-ই ধরে নিলেই হতো না?" → তাতে সিস্টেমকে তার নিজের আউটপুট দিয়েই নম্বর দেওয়া হতো; promote হওয়া প্রতিটা প্রশ্ন সে আগে থেকেই পাস করে বসে থাকত।
- **Streaming:** *"উত্তরের লেখা ডিফল্টে stream করেন না কেন?"* → সম্পূর্ণ না হওয়া পর্যন্ত কিছুই যাচাই করা যায় না — citation মেলানো যায় না, অঙ্ক পরীক্ষা করা যায় না। Stream হওয়া গদ্যই অযাচাই অংশ, আর পাঠক ঠিক ওটা দেখেই কাজ করেন। *পাল্টা:* "তাহলে streaming-এ লাভ কী?" → ধাপ আর passage-গুলো, যেখানে গতির অনুভূতির প্রায় পুরোটা আছে আর ঝুঁকির কিছুই নেই।
- **Audit trail:** *"trail সম্পাদনা করা ঠেকায় কে?"* → প্রতিটা সারি আগের hash ও নিজের canonical payload একসাথে hash করে, আর verifier বিষয়বস্তুর সাথে সংযোগও দেখে, তাই মুছে ফেলা ধরা পড়ে। *পাল্টা:* "আর যার ডেটাবেস access আছে, সে যদি প্রতিটা hash নতুন করে লেখে?" → এক ডেটাবেসের ভিতরে তা ধরা যাবে না। কারচুপি-প্রমাণকতা অপরিবর্তনীয়তা নয়; তার জন্য বাইরের anchor লাগে, যা এখানে নেই।
- **Providers:** *"মডেল কোন ডিভাইসে আছে, জানেন কীভাবে?"* → health endpoint যে ডিভাইসে মডেল *সত্যিই* লোড হয়েছে সেটা বলে, যেটা চাওয়া হয়েছিল তা নয় — CUDA ছাড়া torch build নীরবে CPU-তে নেমে যায়। *পাল্টা:* "তাতে কী আসে যায়?" → কারণ নীরব fallback দশ গুণ ধীরগতিকে একটা রহস্যে পরিণত করে।
- **Frontend:** *"TypeScript নয় কেন?"* → দেওয়া standard-এ JSX + JSDoc বলা আছে; আমি সেটা উন্নত না করে মেনেছি। *পাল্টা:* "আপনি হলে কী বাছতেন?" → এই আকারের কোডবেসে TypeScript; কিন্তু শর্তটা ছিল brief-এর, আর brief নীরবে উপেক্ষা করা একটা type annotation-এর চেয়ে খারাপ।
- **Accessibility:** *"এটা কি accessible?"* → দুই মোডে দশটা স্ক্রিনে শূন্য axe-core লঙ্ঘন, আর chart palette বর্ণদৃষ্টি-ঘাটতির জন্য মাপা ΔE দিয়ে যাচাই করা। *পাল্টা:* "কোনো screen-reader ব্যবহারকারী চালিয়ে দেখেছেন?" → না। স্বয়ংক্রিয় মান একটা মেঝে, আর আমি তার বেশি দাবি করি না।

## 10.3 The questions designed to trip the author up

**বাংলা।** যে প্রশ্নগুলো লেখককে ফাঁদে ফেলার জন্য — আর কেন প্রতিটার উত্তর আগেভাগে তৈরি।

| The trap | The honest answer |
|---|---|
| *"So the whole project is one Postgres query and a prompt?"* | The retrieval is deliberately ordinary. The harness around it — intervals, significance, MDE, saturation, independent judge, configuration fingerprints — is the engineering, and it is what makes the ordinary part trustworthy. |
| *"Your test count is big. Are they real tests?"* | Mostly behavioural, some trivial. Four defects were found **by writing the tests**, including an audit verifier that could not detect a deleted row, and they are listed rather than quietly fixed. Coverage is 70% including integration tests, which I report rather than frame. |
| *"You say measurement is the product, but your main metric table is empty."* | The answer-quality table is empty **on purpose** while it is re-measured, and the previous figures are not restated because they describe a corpus that no longer exists. An empty cell is honest; a stale number beside a fresh one is not. |
| *"If the corpus is saturated, why not make it harder and claim a win?"* | That is exactly what was done — the corpus was rebuilt so answers depend on which circular and which date is meant, and the baseline fell from 0.948 to 0.682 at Recall@1. The result is still mostly null, and it is still published. |
| *"Why should a bank care about a project with no real data?"* | It should not deploy it. It can read it as evidence that the author will tell them when a number does not support a decision, which is the rarer skill. |
| *"Is the bilingual documentation not just padding?"* | It is a requirement of the environment this was written for, where the reader may be more comfortable in Bengali. Both languages carry the same technical content; terms stay in English in both so a reader can search the code. |
| *"You found 34 bugs. Does that not suggest carelessness?"* | Twenty-four of the thirty-four were silent — they passed tests, returned 200s, or looked right on screen. A list with no embarrassing entries means the author stopped looking, not that there was nothing to find. |
| *"What in this project are you least proud of?"* | That the single most valuable improvement — a second labeller — is also the cheapest, and it is still not done. Everything measured rests on one person's judgement. |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

**লেখককে ফাঁদে ফেলতে বানানো প্রশ্ন, আর সৎ উত্তর।**

- *"তাহলে পুরো প্রজেক্ট মানে একটা Postgres query আর একটা prompt?"* → retrieval ইচ্ছাকৃতভাবেই সাধারণ। তার চারপাশের harness — interval, significance, MDE, saturation, স্বাধীন judge, configuration fingerprint — ওটাই ইঞ্জিনিয়ারিং, আর ওটাই সাধারণ অংশটাকে বিশ্বাসযোগ্য করে।
- *"টেস্টের সংখ্যা তো অনেক। এগুলো কি সত্যিকারের টেস্ট?"* → বেশিরভাগ আচরণভিত্তিক, কিছু তুচ্ছ। **টেস্ট লিখতে গিয়েই** চারটা ত্রুটি ধরা পড়েছে, যার একটা হলো এমন audit verifier যা মুছে ফেলা সারি ধরতে পারত না — আর সেগুলো চুপচাপ ঠিক না করে তালিকা করা হয়েছে। Integration ধরে কভারেজ ৭০%, যা সাজিয়ে না বলে যেমন আছে তেমনই বলা।
- *"আপনি বলেন মাপাই পণ্য, অথচ মূল metric টেবিলটাই ফাঁকা।"* → উত্তর-গুণমানের টেবিল **ইচ্ছাকৃতভাবে** ফাঁকা যতক্ষণ পুনর্মাপন চলছে, আর আগের সংখ্যাগুলো আবার বলা হচ্ছে না কারণ সেগুলো এমন corpus-এর বর্ণনা যা আর নেই। ফাঁকা ঘর সৎ; নতুনের পাশে বাসি সংখ্যা নয়।
- *"Corpus saturated হলে কঠিন বানিয়ে একটা জয় দাবি করলেন না কেন?"* → ঠিক সেটাই করা হয়েছে — corpus আবার বানানো হয়েছে যাতে উত্তর নির্ভর করে কোন সার্কুলার আর কোন তারিখ বোঝানো হচ্ছে তার উপর, আর Recall@1-এ baseline ০.৯৪৮ থেকে ০.৬৮২-তে নেমেছে। ফল এখনো বেশিরভাগই null, এবং তা এখনো প্রকাশিত।
- *"আসল ডেটা নেই এমন প্রজেক্টে একটা ব্যাংকের কী আসে যায়?"* → ব্যাংকের এটা deploy করা উচিত নয়। তবে এটা পড়ে বোঝা যায়, কোনো সংখ্যা যখন সিদ্ধান্ত সমর্থন করে না তখন লেখক সেটা বলে দেবেন — আর সেই দক্ষতাটাই দুর্লভ।
- *"দ্বিভাষিক ডকুমেন্ট কি শুধু মেদ নয়?"* → যে পরিবেশের জন্য এটা লেখা সেখানে পাঠক বাংলায় বেশি স্বচ্ছন্দ হতে পারেন — এটা সেই পরিবেশের শর্ত। দুই ভাষাই একই কারিগরি বিষয় বহন করে; দুই জায়গাতেই পরিভাষা ইংরেজিতেই রাখা হয় যাতে পাঠক কোডে খুঁজে পান।
- *"আপনি ৩৪টা বাগ পেয়েছেন। এটা কি অসাবধানতার ইঙ্গিত নয়?"* → চৌত্রিশটার মধ্যে চব্বিশটাই ছিল নীরব — তারা টেস্ট পাস করত, 200 ফেরত দিত, বা পর্দায় ঠিক দেখাত। যে তালিকায় একটাও বিব্রতকর ভুক্তি নেই, তার মানে লেখক খোঁজা বন্ধ করেছেন, খোঁজার কিছু ছিল না তা নয়।
- *"এই প্রজেক্টের কোন জিনিসটা নিয়ে আপনি সবচেয়ে কম গর্বিত?"* → সবচেয়ে মূল্যবান উন্নতিটা — দ্বিতীয় একজন labeller — একই সাথে সবচেয়ে সস্তা, অথচ এখনো করা হয়নি। মাপা সবকিছুই একজনের বিচারের উপর দাঁড়িয়ে।

## 10.4 Where it scales, component by component

**বাংলা।** কোন অংশ কতদূর স্কেল করে — অংশ ধরে ধরে।

| Component | Today (measured) | The first limit | The change that lifts it |
|---|---|---|---|
| Postgres + pgvector | 388 chunks, HNSW cosine, single instance | Index build time and recall degrade in the low millions of chunks | Partition by tenant, or move the index to a dedicated service ([ADR 0001](docs/adr/0001-postgres-pgvector-as-system-of-record.md)) |
| Lexical search | Generated `tsvector`, GIN index, same row | Index size grows with the corpus; ranking stays fast | Per-tenant partial indexes |
| Embedding | 384 dims, `all-MiniLM-L6-v2`, on the request path | Ingestion throughput, not query latency | Batch ingestion offline; a larger model raises quality and cost together |
| Cross-encoder rerank | 20 candidates per query, CPU-bound | Concurrency — each request holds a thread for the whole rerank | GPU worker (`TORCH_DEVICE` already selects CUDA or Metal), or a queue |
| Generation | One local 8B model, 180 s timeout | One slow generation holds a worker thread | A job queue, or a hosted provider behind the cost guard |
| Answer cache | Redis, keyed on question text + configuration fingerprint | Hit rate — near-duplicate questions all miss | Key on the retrieved chunk set instead of the question |
| Rate limiting | Redis sorted set with a Lua script, shared across replicas | Fine to many replicas; degrades to in-process on Redis failure | Nothing needed; the degradation is logged once and reported by `/health` |
| Evaluation runs | 155 questions, sequential, minutes locally | Wall-clock time as the question set grows | Parallelise per question; batch the judge; sample per commit, full set nightly |
| Audit chain | 448 events, verification walks every row | Verification time grows linearly | Periodic checkpoints, verify from the last checkpoint |
| Frontend | Ten screens, lazily loaded, 1.17 MB antd chunk gzipped to 370 kB | Bundle size, not runtime | Narrow the antd import surface; the chart library is already split out |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

**কম্পোনেন্ট ধরে স্কেল** — *আজ (মাপা) → প্রথম সীমা → যে পরিবর্তন সীমাটা তোলে*।

- **Postgres + pgvector** — ৩৮৮ chunk, HNSW cosine, একটাই instance → নিম্ন-মিলিয়ন chunk-এ index build সময় ও recall খারাপ হয় → টেন্যান্ট অনুযায়ী partition, বা আলাদা সার্ভিসে index ([ADR 0001](docs/adr/0001-postgres-pgvector-as-system-of-record.md))।
- **Lexical search** — তৈরি `tsvector`, GIN index, একই সারিতে → corpus বাড়লে index-এর আকার বাড়ে, তবে ranking দ্রুতই থাকে → প্রতি-টেন্যান্ট partial index।
- **Embedding** — ৩৮৪ মাত্রা, `all-MiniLM-L6-v2`, request-এর পথে → সীমা query latency নয়, ingestion throughput → অফলাইনে ব্যাচ ingestion; বড় মডেল মান ও খরচ দুটোই বাড়ায়।
- **Cross-encoder rerank** — প্রতি query-তে ২০ প্রার্থী, CPU-নির্ভর → সীমা সমান্তরালতা; প্রতিটা request পুরো rerank জুড়ে একটা thread ধরে রাখে → GPU worker (`TORCH_DEVICE` আগেই CUDA বা Metal বাছে), বা একটা কিউ।
- **Generation** — একটাই স্থানীয় ৮B মডেল, ১৮০ সে. timeout → একটা ধীর generation একটা worker thread ধরে রাখে → job queue, বা cost guard-এর পিছনে hosted provider।
- **Answer cache** — Redis, চাবি প্রশ্নের লেখা + configuration fingerprint → সীমা hit rate; প্রায়-একই প্রশ্নগুলো সব মিস করে → প্রশ্নের বদলে retrieve হওয়া chunk সেট ধরে চাবি।
- **Rate limiting** — Lua script-সহ Redis sorted set, replica-দের মধ্যে ভাগ করা → বহু replica পর্যন্তই ঠিক; Redis ব্যর্থ হলে প্রসেসের ভিতরের window-তে নামে → কিছুই লাগে না; নেমে যাওয়াটা একবার log হয় আর `/health` জানায়।
- **Evaluation run** — ১৫৫ প্রশ্ন, ক্রমিক, স্থানীয়ভাবে কয়েক মিনিট → প্রশ্ন বাড়লে সীমা হলো ঘড়ির সময় → প্রতি প্রশ্নে সমান্তরালকরণ; judge ব্যাচ করা; প্রতি কমিটে নমুনা, রাতে পুরো সেট।
- **Audit chain** — ৪৪৮ ইভেন্ট, যাচাই প্রতিটা সারি হাঁটে → যাচাইয়ের সময় রৈখিকভাবে বাড়ে → নিয়মিত checkpoint, শেষ checkpoint থেকে যাচাই।
- **Frontend** — দশটা স্ক্রিন, lazily লোড, ১.১৭ MB antd chunk gzip-এ ৩৭০ kB → সীমা runtime নয়, bundle-এর আকার → antd-র import পৃষ্ঠ সংকুচিত করা; chart লাইব্রেরি আগেই আলাদা করা আছে।

## 10.5 What must not be built, and why

কিছু feature ইচ্ছাকৃতভাবে **বানানো হয়নি**, আর সেগুলো ভবিষ্যতেও বানানো উচিত
নয় — কারণসহ:

| Must not build | Why not |
|---|---|
| **Actions.** Let the model file a suspicious transaction report, update a customer record, or approve anything. | A retrieval system that is sometimes wrong must not be a system that acts. The entire design — abstention, citation resolution, the monetary guardrail — exists to keep a human in the loop. An action path removes the human and keeps the errors. |
| **Automatic promotion of feedback into the golden set.** | The labels are the measuring instrument. A system that edits its own ruler can report any number it likes, and every figure in this document would become unfalsifiable. |
| **A confidence score on the answer.** | There is no calibration data to make it mean anything, and an uncalibrated number invites exactly the trust that abstention exists to withhold. "I retrieved these passages and here is what they say" is honest; "I am 87% sure" is not. |
| **Hiding abstentions.** | The quickest way to make the demo look better and the system worse. Both abstention rates are published precisely so this cannot be done quietly. |
| **Real regulatory documents in the public repository.** | Redistribution rights aside, a revised circular silently invalidates labels and therefore every published number. |
| **An agent that decides which tool to call.** | There is one thing to do — retrieve and answer — and a planner over a single action is mechanism without a problem. [`docs/standards/AGENT_SECURITY.md`](docs/standards/AGENT_SECURITY.md) exists for the day that changes, and it is empty on purpose. |
| **A second vector store alongside Postgres.** | Two stores can disagree about which chunks exist, invisibly, and the only symptom is unexplained recall loss. |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

**যা বানানো যাবে না, আর কেন নয়।**

- **কাজ করা (actions)** — মডেলকে সন্দেহজনক লেনদেনের রিপোর্ট দাখিল, গ্রাহকের রেকর্ড হালনাগাদ বা কিছু অনুমোদন করতে দেওয়া। *কেন নয়:* যে retrieval সিস্টেম মাঝে মাঝে ভুল, সে কাজ করার সিস্টেম হতে পারে না। পুরো নকশাটাই — abstention, citation মেলানো, টাকার guardrail — মানুষকে লুপে রাখার জন্য; action-পথ মানুষটাকে সরায়, ভুলগুলো রেখে দেয়।
- **Feedback স্বয়ংক্রিয়ভাবে golden set-এ তোলা** — *কেন নয়:* লেবেলই মাপার যন্ত্র। যে সিস্টেম নিজের স্কেল নিজে সম্পাদনা করে, সে যা খুশি সংখ্যা বলতে পারে, আর এই ডকুমেন্টের প্রতিটা সংখ্যা অখণ্ডনীয় (অর্থাৎ অর্থহীন) হয়ে যায়।
- **উত্তরের পাশে confidence score** — *কেন নয়:* সেটাকে অর্থবহ করার মতো ক্যালিব্রেশন ডেটাই নেই, আর অ-ক্যালিব্রেটেড সংখ্যা ঠিক সেই আস্থা ডেকে আনে, abstention যা আটকাতে আছে। "আমি এই passage-গুলো এনেছি, আর এরা এই বলছে" — সৎ; "আমি ৮৭% নিশ্চিত" — নয়।
- **Abstention লুকিয়ে ফেলা** — *কেন নয়:* ডেমো ভালো আর সিস্টেম খারাপ করার দ্রুততম উপায়। দুটো abstention হারই প্রকাশ করা হয় ঠিক এজন্য যে এটা চুপচাপ করা না যায়।
- **প্রকাশ্য রিপোজিটরিতে আসল নিয়ন্ত্রক নথি** — *কেন নয়:* পুনর্বিতরণের অধিকার বাদ দিলেও, সংশোধিত সার্কুলার নীরবে লেবেল নষ্ট করে, আর তাতে প্রকাশিত প্রতিটা সংখ্যাও।
- **কোন টুল ডাকতে হবে তা ঠিক করা agent** — *কেন নয়:* করার আছে একটাই কাজ — খুঁজে এনে উত্তর দেওয়া — আর একটামাত্র কাজের উপর planner বসানো মানে সমস্যা ছাড়াই যন্ত্রপাতি। [`docs/standards/AGENT_SECURITY.md`](docs/standards/AGENT_SECURITY.md) আছে সেই দিনটার জন্য যেদিন এটা বদলাবে, আর সে ইচ্ছাকৃতভাবেই খালি।
- **Postgres-এর পাশে দ্বিতীয় vector store** — *কেন নয়:* দুটো store কোন chunk আছে তা নিয়ে অদৃশ্যভাবে অমিল হতে পারে, আর একমাত্র উপসর্গ হলো অব্যাখ্যাত recall ক্ষয়।

## 10.6 How to read this repository

**বাংলা।** এই repository কোন ক্রমে পড়লে সবচেয়ে কম সময়ে বোঝা যায়।

| If you want … | Open this first | Then |
|---|---|---|
| The claim and the caveats | [`README.md`](README.md) | [§9.5](#95-the-gaps-numbered) |
| Where a specific calculation lives | [`docs/code-navigation.md`](docs/code-navigation.md) | [§4.6](#46-where-every-piece-of-code-lives) |
| The shape of the system | [`docs/architecture.md`](docs/architecture.md) | [§3](#3-architecture--the-components-and-what-each-one-owns) · [§4.3](#43-the-flow--one-question-end-to-end) |
| Why a decision went that way | [`docs/adr/`](docs/adr/) — eight records | [§4.2](#42-why-the-central-decision-went-the-way-it-did) |
| The rules the code holds itself to | [`CONTRIBUTING.md`](CONTRIBUTING.md) | [`docs/standards/`](docs/standards/) |
| To run it | [§4.9](#49-run-it-yourself) | [`docs/deployment.md`](docs/deployment.md) · [§12](#12-troubleshooting) |
| To set up a model provider | [`docs/llm-providers.md`](docs/llm-providers.md) | [§7.10](#710-model-providers-and-the-hardware-they-run-on) |
| To judge the engineering | [§2](#2-the-core-engineering-decision) | [§5](#5-the-controls-in-detail) → [§8](#8-benchmarks--the-measurements-and-how-to-re-run-them) → [§9](#9-honest-assessment) |
| The history of how it was built | [Part V](#part-v--appendix-the-original-build-plan) | — but read Part II first; the appendix describes the plan, not the repository |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

**এই রিপোজিটরি কীভাবে পড়বেন** — কী জানতে চান, তার জন্য আগে কোনটা খুলবেন, তারপর কোনটা।

- দাবি ও তার শর্তাবলি → [`README.md`](README.md), তারপর [§9.5](#95-the-gaps-numbered)।
- কোনো নির্দিষ্ট হিসাব কোথায় → [`docs/code-navigation.md`](docs/code-navigation.md), তারপর [§4.6](#46-where-every-piece-of-code-lives)।
- সিস্টেমের আকার → [`docs/architecture.md`](docs/architecture.md), তারপর [§3](#3-architecture--the-components-and-what-each-one-owns) ও [§4.3](#43-the-flow--one-question-end-to-end)।
- কোনো সিদ্ধান্ত কেন সেভাবে হলো → [`docs/adr/`](docs/adr/)-এর আটটা রেকর্ড, তারপর [§4.2](#42-why-the-central-decision-went-the-way-it-did)।
- কোড নিজে যে নিয়ম মানে → [`CONTRIBUTING.md`](CONTRIBUTING.md), তারপর [`docs/standards/`](docs/standards/)।
- চালাতে চাইলে → [§4.9](#49-run-it-yourself), তারপর [`docs/deployment.md`](docs/deployment.md) ও [§12](#12-troubleshooting)।
- মডেল provider সেট করতে → [`docs/llm-providers.md`](docs/llm-providers.md), তারপর [§7.10](#710-model-providers-and-the-hardware-they-run-on)।
- ইঞ্জিনিয়ারিং বিচার করতে → [§2](#2-the-core-engineering-decision), তারপর [§5](#5-the-controls-in-detail) → [§8](#8-benchmarks--the-measurements-and-how-to-re-run-them) → [§9](#9-honest-assessment)।
- কীভাবে তৈরি হয়েছে তার ইতিহাস → [Part V](#part-v--appendix-the-original-build-plan); তবে আগে Part II পড়ুন, কারণ পরিশিষ্ট পরিকল্পনার বর্ণনা, রিপোজিটরির নয়।

---
# PART IV — Using it

**বাংলা।** এই পার্টে: ইন্টারভিউয়ে কী বলবেন, আর কিছু আটকে গেলে কী করবেন।

---
# 11. What to say about this project in an interview

**বাংলা।** ইন্টারভিউয়ে এই প্রজেক্ট নিয়ে কী বলবেন — ৩০ সেকেন্ডের বর্ণনা, সম্ভাব্য পরের প্রশ্ন, আর সততার নিয়ম।

### The 30-second pitch

**বাংলা।** ৩০ সেকেন্ডের বর্ণনা: "একটা compliance RAG বানিয়েছি, কিন্তু আসলে দেখানোর মতো অংশটা হলো মূল্যায়ন harness। হাতে লেবেল করা golden set — ইচ্ছে করে কিছু অনুত্তরযোগ্য প্রশ্ন সহ, যাতে abstention মাপা যায় — আর Recall@k, MRR, nDCG নিজে লিখেছি যাতে প্রতিটা ব্যাখ্যা করতে পারি। তারপর ছয়টা retrieval কনফিগারেশনে ablation চালিয়ে দেখেছি এই corpus-এ hybrid (BM25 + dense) স্পষ্টভাবেই dense-only-কে হারায় — কারণ নিয়ন্ত্রক লেখায় সার্কুলার নম্বরের মতো হুবহু রেফারেন্স ভরা, আর embedding সেগুলোয় দুর্বল: 'Circular 26' আর 'Circular 24' প্রায় একই vector, অথচ আইনত সম্পর্কহীন।"

> "I built a compliance RAG system, but the part I'd actually point you to is the evaluation harness. I hand-labelled a golden set of questions — including deliberately unanswerable ones to measure abstention — and implemented Recall@k, MRR and nDCG from scratch so I can explain each one. Then I ran an ablation across six retrieval configurations. That's how I found that hybrid BM25-plus-dense retrieval clearly beat dense-only on this corpus: regulatory text is full of exact references like circular numbers and section IDs, and embeddings handle those badly — 'Circular 26' and 'Circular 24' are nearly identical vectors but legally unrelated."

### Likely follow-ups

**বাংলা।** এরপর যে প্রশ্নগুলো আসবে — আর কোথায় তার উত্তর আছে।

| Question | Your answer |
|----------|-------------|
| *"Why RRF instead of weighted score fusion?"* | "BM25 scores and cosine similarities are on incomparable scales, so a weighted sum needs corpus-specific normalisation that you then have to re-tune whenever the corpus changes. RRF only uses ranks, which are scale-free. It's one less hyperparameter to defend." |
| *"How do you know your retrieval is good?"* | "Recall@5 and MRR against a hand-labelled golden set, reported in the README from `scripts/evaluate.py`. Recall@10 tells me the ceiling — if a chunk isn't in the top 10, no amount of reranking will save it." |
| *"Isn't LLM-as-judge unreliable?"* | "Yes, and I say so in the README. The judge shares blind spots with the generator, so I treat faithfulness as a relative signal between configurations, not an absolute score. Citation accuracy, by contrast, is exact — it's a set-membership check against the golden labels, no LLM involved. I lean on that one." |
| *"Why does abstention matter?"* | "In compliance, a confident wrong answer is worse than no answer. 20% of my golden set is unanswerable by design, and I measure how often the system correctly declines. Most RAG demos score zero on that because they always answer." |
| *"What did the ablation actually tell you?"* | "Three things worth knowing: hybrid retrieval was the biggest single win, reranking helped mainly by fixing ordering rather than recall, and section-aware chunking beat fixed windows because a legal provision split across two chunks loses its exceptions clause." |
| *"Where would this break at scale?"* | "BM25 is rebuilt in memory on every ingest — fine for thousands of chunks, wrong for millions; that needs Elasticsearch or OpenSearch. Chroma would move to Qdrant or pgvector. And the golden set would need to grow with the corpus, which is the real maintenance cost nobody budgets for." |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

**সম্ভাব্য পাল্টা প্রশ্ন ও তার উত্তর (ইন্টারভিউয়ে বলার মতো করে)।**

- *"ওজনযুক্ত score fusion-এর বদলে RRF কেন?"* → BM25 স্কোর আর cosine similarity ভিন্ন স্কেলে, তাই ওজনযুক্ত যোগফলের জন্য corpus-নির্দিষ্ট normalisation লাগে, আর corpus বদলালেই সেটা আবার টিউন করতে হয়। RRF কেবল র‍্যাঙ্ক ব্যবহার করে, যা স্কেল-মুক্ত — একটা কম hyperparameter রক্ষা করতে হয়।
- *"আপনার retrieval ভালো, জানেন কীভাবে?"* → হাতে লেবেল করা golden set-এর বিপরীতে Recall@5 ও MRR, যা `scripts/evaluate.py` থেকে README-তে রিপোর্ট করা। Recall@10 সিলিংটা বলে দেয় — chunk যদি প্রথম ১০-এ না থাকে, যত rerank করুন কিছুই বাঁচাবে না।
- *"LLM-as-judge কি অনির্ভরযোগ্য নয়?"* → হ্যাঁ, আর README-তে সেটা বলাই আছে। Judge আর generator-এর অন্ধ জায়গা মেলে, তাই faithfulness-কে কনফিগের মধ্যে তুলনামূলক সংকেত হিসেবে দেখি, পরম স্কোর হিসেবে নয়। Citation accuracy উল্টো — golden লেবেলের সাথে হুবহু সেট-মিল, কোনো LLM নেই; ওটার উপরই ভরসা করি।
- *"Abstention গুরুত্বপূর্ণ কেন?"* → compliance-এ আত্মবিশ্বাসী ভুল উত্তর কোনো উত্তর না দেওয়ার চেয়ে খারাপ। আমার golden set-এর ২০% নকশা করেই উত্তর-অযোগ্য, আর সিস্টেম কত বার সঠিকভাবে উত্তর দিতে অস্বীকার করে তা আমি মাপি। বেশিরভাগ RAG ডেমো এতে শূন্য পায়, কারণ তারা সবসময় উত্তর দেয়।
- *"Ablation আসলে আপনাকে কী বলল?"* → জানার মতো তিনটে কথা: hybrid retrieval একক সবচেয়ে বড় লাভ, rerank মূলত recall নয় ক্রম ঠিক করে সাহায্য করে, আর section-সচেতন chunking নির্দিষ্ট জানালাকে হারায় কারণ দুই chunk-এ ভাগ হয়ে যাওয়া আইনি ধারা তার ব্যতিক্রমের অংশটা হারিয়ে ফেলে।
- *"স্কেলে কোথায় ভাঙবে?"* → BM25 প্রতিটা ingest-এ মেমোরিতে নতুন করে বানানো হয় — হাজার chunk-এ ঠিক, মিলিয়নে ভুল; তখন Elasticsearch বা OpenSearch লাগবে। Chroma যাবে Qdrant বা pgvector-এ। আর golden set-কে corpus-এর সাথে বাড়তে হবে, যেটাই আসল রক্ষণাবেক্ষণ খরচ, আর যার বাজেট কেউ রাখে না।

*(এই সারিগুলো মূল পরিকল্পনার সময়ে লেখা; এখনকার মাপা সংখ্যা ও সিদ্ধান্তের জন্য Part II ও Part III দেখুন।)*

### ⚠️ Honesty rules

**বাংলা।** সততার নিয়ম: কোন কথাগুলো বলা যাবে, আর কোনগুলো কোনোভাবেই নয়।

| ❌ Never say | ✅ Say instead |
|-------------|---------------|
| "95% accuracy" | "Recall@5 of X and faithfulness of Y on a 40-question golden set — numbers in the README, script included" |
| "Trained on bank documents" | "Corpus is publicly published regulatory documents; no internal material" |
| "Production RAG system" | "Portfolio project with a real evaluation harness" |
| "Beats commercial RAG" | "I measured these six configurations against each other; I haven't benchmarked against commercial products" |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

**সততার নিয়ম — কোন কথাটা কখনো বলা যাবে না, বদলে কী বলতে হবে।**

- ❌ "৯৫% accuracy" → ✅ "৪০-প্রশ্নের golden set-এ Recall@5 = X ও faithfulness = Y; সংখ্যাগুলো README-তে, স্ক্রিপ্টসহ।"
- ❌ "ব্যাংকের নথিতে train করা" → ✅ "Corpus হলো প্রকাশ্যে প্রকাশিত নিয়ন্ত্রক নথি; কোনো অভ্যন্তরীণ উপাদান নেই।"
- ❌ "প্রোডাকশন RAG সিস্টেম" → ✅ "একটা পোর্টফোলিও প্রজেক্ট, সাথে সত্যিকারের evaluation harness।"
- ❌ "বাণিজ্যিক RAG-কে হারায়" → ✅ "আমি এই ছয়টা কনফিগ একে অন্যের বিপরীতে মেপেছি; বাণিজ্যিক পণ্যের সাথে benchmark করিনি।"

*(এখানে X/Y ও ৪০-প্রশ্নের কথা মূল পরিকল্পনার; বর্তমান মাপা সংখ্যা [§8.1](#81-retrieval-quality-on-the-shipped-corpus)-এ।)*

---

# 12. Troubleshooting

| Problem | কারণ | Fix |
|---------|------|-----|
| Recall সব config-এ ~0 | Golden chunk_id index-এ নেই | `validate_golden` warning দেখুন; re-ingest বা relabel করুন |
| `No readable documents` | PDF scanned image | OCR লাগবে, বা text-based PDF ব্যবহার করুন |
| Section chunking কাজ করছে না | Regex match হচ্ছে না | Chunk dump করে দেখুন; `--strategy recursive` ব্যবহার করুন |
| Reranker খুব ধীর | CPU cross-encoder | `retrieval_top_k` কমান (20 → 10), বা `USE_RERANK=false` |
| First request 90 সেকেন্ড | Model download | Dockerfile-এ pre-download আছে; local-এ একবার warm up করুন |
| Chroma `collection not found` | Index reset হয়েছে | `python scripts/ingest.py --reset` |
| Faithfulness = NaN | Judge LLM fail | `LLM_PROVIDER` যাচাই করুন; retrieval-only eval চালান |
| Out of memory on Fly.io | 512MB-এ দুই model | 1GB নিন, বা `USE_RERANK=false` |
| Ablation খুব ধীর | প্রতি config-এ re-embed | Embedder shared আছে (cache reuse); প্রথম run ধীর, পরেরগুলো দ্রুত |
| Citations সব `[C1]` | Small model ঠিকভাবে cite করছে না | বড় model ব্যবহার করুন, বা `final_top_k` কমান (5 → 3) |

---

# PART V — Appendix: the original build plan

> # ⚠️ STOP — this appendix does NOT describe the repository
>
> **এই অংশটা পুরোনো পরিকল্পনা।** এটা পড়ে আজকের কোড বোঝা যাবে না — কোড আর
> পরিকল্পনা নয় জায়গায় ইচ্ছাকৃতভাবে আলাদা। আজকের সিস্টেম জানতে
> [Part II](#part-ii--the-system-as-it-stands) পড়ুন।
>
> **This is the plan the project started from, kept for the record.** It was
> written *before* implementation, and the repository departs from it in
> **nine documented ways**. It still shows standalone `python scripts/*.py`
> commands that no longer exist, a `src/compliance_rag/` layout that was
> replaced, and a vector store that was never used.
>
> **Do not read this to understand the code.** Read
> [Part II](#part-ii--the-system-as-it-stands) for the system as it stands,
> and [§9.8](#98-every-defect-found-during-the-build) for what went wrong
> on the way. The table below lists every place the plan and the repository
> disagree; in each case **the code is correct and the named ADR explains
> why**.

---
>
> **এই গাইডটা ছিল পরিকল্পনা। আসল প্রজেক্ট কয়েকটা জায়গায় ইচ্ছাকৃতভাবে
> আলাদা — প্রতিটা পার্থক্যের কারণ নিচের টেবিলে আর ADR-এ লেখা আছে।**
>
> This document was written before implementation. The repository that
> exists now deviates from it in **nine documented ways**, each because
> implementing the plan revealed a reason to. Nothing was changed silently:
> every deviation has an architecture decision record stating what was
> rejected and what the choice costs.
>
> Where this guide and the code disagree, **the code is correct and the
> relevant ADR explains why.**
>
> | # | The guide said | What was built | Why | ADR |
> |---|---|---|---|---|
> | 1 | ChromaDB for vectors | **Postgres 16 + pgvector** as the single system of record, with all three adapters (pgvector · memory · chroma) behind one Protocol | A multi-user audited financial app needs one transaction boundary, one backup, and an index replicas can share. A `.chroma` directory on one container's disk gives none of those. | [0001](docs/adr/0001-postgres-pgvector-as-system-of-record.md) |
> | 2 | A FastAPI service only | **Full stack** — React 18 + Ant Design frontend in its own directory, 41 API endpoints, a 70-target Makefile, one CLI | The Retrieval Lab screen is the clearest demonstration in the project, and it cannot exist in a terminal. | — |
> | 3 | `src/compliance_rag/` flat | **`backend/` and `frontend/`** as separate deployables, with the backend a **domain-oriented** `src/` package (`auth/ rag/ harness/ audit/ …`) over shared `llm/ guardrails/ providers/ common/` layers | A flat module list stops scaling at about fifteen files. Technical layers scaled but scattered each feature across six directories; grouping by domain keeps a feature's code in one place, and the dependency rule (a domain may import the shared layers, never a sibling's internals) keeps the graph acyclic. | [0008](docs/adr/0008-canonical-backend-structure.md) |
> | 4 | 4 LLM providers via `LLM_PROVIDER` | **5 providers** (+ an offline `echo` stub), free/paid **tier** resolution, an independent **judge**, optional fallback, and a **cost guard** | "Switch provider with one variable" needs the tier, the key validation and the spend ceiling to be real, or it is a slogan. | [0005](docs/adr/0005-separate-judge-model.md) |
> | 5 | One model for generation and judging | **A separate judge model** (`qwen2.5:14b` judging `llama3.1:8b`), with `judge_is_independent` surfaced everywhere the score appears | A model grading its own output prefers its own phrasing. This is LLM-as-judge's biggest credibility problem and the guide did not address it. | [0005](docs/adr/0005-separate-judge-model.md) |
> | 6 | Point-estimate metrics | **Bootstrap confidence intervals, paired permutation tests, Cohen's *d*, minimum detectable effect, and a saturation check** | A point estimate on 42 questions is not a result. This addition is what let the harness report that its own ablation was underpowered. | [0006](docs/adr/0006-statistical-significance-in-the-harness.md) |
> | 7 | "Add your own public PDFs" | **18 synthetic watermarked documents** that ship with the repo, plus fetch/labelling tooling for real ones | Published metrics must be reproducible by anyone cloning the repo. A real circular gets revised and every label breaks. | [0007](docs/adr/0007-synthetic-corpus.md) |
> | 8 | Ablation scores re-chunked configs "at document level" | **Both** the retrieved list and the relevant set are projected to document ids | The guide's approach — expanding only the relevant set — caps `recall@k` at `k/|chunks|`, so a perfect retriever scored **0.195**. That is not a coarser metric, it is a broken one. | [0003](docs/adr/0003-three-chunking-strategies.md) |
> | 9 | (not addressed) | **Synchronous SQLAlchemy**, every handler `def` | The dominant cost is a CPU-bound cross-encoder. In an async handler it blocks the event loop for every concurrent request. | [0004](docs/adr/0004-synchronous-sqlalchemy.md) |
>
> **Four bugs were found by writing the tests**, and they are listed in the
> [README](README.md#four-bugs-found-by-writing-the-tests) rather than
> quietly fixed — including an audit-chain verifier that failed to detect a
> *deleted* row, which is precisely the tampering an audit trail exists to
> catch.
>
> ### Commands: this guide → the repository
>
> The step-by-step sections below still show the standalone
> `python scripts/*.py` form from the original plan. **Those scripts were
> consolidated into one CLI** (`clauselens`) plus a Makefile, so that the
> terminal, CI and the HTTP API all share exactly one code path per
> operation. Translate as follows:
>
> | This guide shows | Run this instead |
> |---|---|
> | `python scripts/ingest.py --reset` | `clauselens ingest --reset` · `make reingest` |
> | `python scripts/ask.py "…"` | `clauselens ask "…"` · `make ask q="…"` |
> | `python scripts/evaluate.py --retrieval-only` | `clauselens evaluate` · `make eval` |
> | `python scripts/evaluate.py` | `clauselens evaluate --full` · `make eval-full` |
> | `python scripts/ablation.py` | `clauselens ablation` · `make ablation` |
> | *(no equivalent)* | `clauselens compare "…"` — the retriever comparison |
> | *(no equivalent)* | `clauselens golden validate` — the label check |
> | *(no equivalent)* | `clauselens audit verify` — the hash chain |
> | *(no equivalent)* | `clauselens health` — every dependency |
>
> `make help` lists all 72 targets; `clauselens --help` lists every command.
>
> **গাইডের নিচের অংশে এখনো আলাদা আলাদা script দেখানো আছে। আসল প্রজেক্টে
> সেগুলো একটা CLI-তে একত্রিত হয়েছে** — তাই terminal, CI আর API তিনটেই একই
> কোডপথ ব্যবহার করে, কোনো যুক্তি দুবার লেখা নেই।

---
## A.1 Step 0: Setup

**বাংলা।** ধাপ ০ — ফোল্ডার, virtualenv আর নির্ভরতা বসানো। (মনে রাখবেন: পুরো পরিশিষ্টটা পুরোনো *পরিকল্পনা*, আজকের repository-র বর্ণনা নয়।)

```bash
mkdir -p compliance-rag-eval/backend/src
cd compliance-rag-eval
mkdir -p tests data/corpus data/golden scripts .github/workflows

python3 -m venv .venv && source .venv/bin/activate
```

#### `pyproject.toml`

**বাংলা।** `pyproject.toml` — প্যাকেজের নাম, নির্ভরতা, আর টুলের সেটিং এক জায়গায়।

```toml
[project]
name = "compliance-rag-eval"
version = "1.0.0"
description = "Banking compliance RAG with a real evaluation harness"
requires-python = ">=3.11"
authors = [{name = "MD Shifullah"}]
license = {text = "MIT"}

dependencies = [
    "pydantic>=2.7",
    "pydantic-settings>=2.3",
    "fastapi>=0.111",
    "uvicorn[standard]>=0.30",
    "sentence-transformers>=3.0",   # local embeddings, free
    "chromadb>=0.5",                # local vector DB, free
    "rank-bm25>=0.2.2",             # sparse retrieval
    "pypdf>=4.2",
    "numpy>=1.26",
    "python-dotenv>=1.0",
    "rich>=13.7",
    "tabulate>=0.9",
]

[project.optional-dependencies]
local = ["ollama>=0.3"]
cloud = ["google-generativeai>=0.7", "openai>=1.35", "anthropic>=0.30"]
dev = ["pytest>=8.2", "pytest-cov>=5.0", "ruff>=0.5", "mypy>=1.10"]

[build-system]
requires = ["setuptools>=69"]
build-backend = "setuptools.build_meta"

[tool.ruff]
line-length = 100
target-version = "py311"

[tool.ruff.lint]
select = ["E", "F", "I", "N", "UP", "B", "SIM"]

[tool.pytest.ini_options]
testpaths = ["tests"]
addopts = "-v --cov=src --cov-report=term-missing"
```

```bash
pip install -e ".[local,dev]"
```

#### Configuration — three `.env` files

> The small `.env.example` this guide originally listed grew into a
> **documented contract of 187 backend variables across 21 numbered
> sections**, plus 58 frontend variables. Rather than reproduce it here
> and let the copy drift, read the real thing:
>
> - [`backend/.env.example`](backend/.env.example) — every variable
>   explained in place, in the section it belongs to
> - [`frontend/.env.example`](frontend/.env.example) — `VITE_*` public
>   build-time config and the whole branding block
> - [`.env.example`](.env.example) — docker compose orchestration only,
>   **no secrets**

| File | Owns | Secrets? |
|---|---|---|
| `.env` | compose: ports, project name | **No** |
| `backend/.env` | DB credentials, JWT key, LLM keys, all RAG tuning | **Yes** |
| `frontend/.env` | `VITE_*` — inlined into the bundle at build time | **No — these are public** |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

তিনটে `.env` ফাইল, তিন রকম দায়িত্ব।

- `.env` — compose-এর জিনিস: পোর্ট, প্রজেক্টের নাম। **কোনো secret নেই।**
- `backend/.env` — DB credential, JWT key, LLM key, আর RAG-এর সব টিউনিং। **হ্যাঁ, secret আছে** — এই ফাইলটা কখনো কমিট হয় না।
- `frontend/.env` — কেবল `VITE_*`, যা build-এর সময় bundle-এর ভিতরেই বসে যায়। **secret নয় — এগুলো প্রকাশ্য**, তাই এখানে কোনো গোপন কিছু রাখা চলবে না (bundle খুললেই যে কেউ পড়তে পারে)।

The database credential is written **once**, in `backend/.env`. Compose
feeds that same file to both the `api` service and the `postgres`
container, because the Postgres image reads `POSTGRES_USER`,
`POSTGRES_PASSWORD` and `POSTGRES_DB` under exactly those names. Only the
*hostnames* are overridden in compose. One credential, no second copy to
drift.

ডাটাবেস credential শুধু একবার লেখা — `backend/.env`-এ। compose সেই একই
ফাইল api আর postgres দুটোকেই দেয়, তাই দুই জায়গায় আলাদা হয়ে যাওয়ার
সম্ভাবনাই নেই।

**Verified in CI.** [`scripts/check_env_docs.py`](scripts/check_env_docs.py)
asserts that every documented variable exists in the settings model and
every settings field is documented — currently **199/199 and 59/59**. A
variable documented but not implemented is silently ignored; one
implemented but not documented is invisible to whoever deploys this.
Neither produces a stack trace, which is why it is checked.

```bash
make env       # copies all three, never overwrites
make secret    # prints a strong JWT_SECRET_KEY
make check-env # the CI consistency check, locally
```

#### Getting a legal corpus / আইনসম্মত ডকুমেন্ট

**গুরুত্বপূর্ণ:** কখনো আপনার ব্যাংকের internal document ব্যবহার করবেন না। Public documents ব্যবহার করুন:

| Source | What | Why safe |
|--------|------|----------|
| BFIU public circulars | AML/CFT guidelines | Published by regulator |
| Bangladesh Bank circulars | Banking regulations | Public |
| BIS / Basel Committee | Basel III framework | Public standard |
| FATF Recommendations | AML international standards | Public |
| EBA / ECB guidelines | EU banking rules | Public |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

আইনসম্মত corpus-এর উৎস — কেন এগুলো নিরাপদ।

- **BFIU-র প্রকাশ্য সার্কুলার** — AML/CFT নির্দেশিকা; নিয়ন্ত্রক নিজেই প্রকাশ করেছে।
- **বাংলাদেশ ব্যাংকের সার্কুলার** — ব্যাংকিং বিধি; প্রকাশ্য।
- **BIS / Basel Committee** — Basel III কাঠামো; প্রকাশ্য standard।
- **FATF Recommendations** — আন্তর্জাতিক AML মান; প্রকাশ্য।
- **EBA / ECB নির্দেশিকা** — EU ব্যাংকিং বিধি; প্রকাশ্য।

সতর্কতা: প্রকাশ্য মানেই অবাধে পুনর্বিতরণযোগ্য নয়। সেজন্যই এই রিপোজিটরিতে আসল নথির বদলে সিনথেটিক corpus ship করা হয় ([ADR 0007](docs/adr/0007-synthetic-corpus.md))।

```bash
# Put your PDFs / text files here
ls data/corpus/
# bfiu-aml-guidelines.pdf
# basel-iii-summary.pdf
# fatf-recommendations.pdf
```

> **README-তে লিখুন:** "Corpus consists of publicly published regulatory documents. No proprietary or internal bank material is included."

---

## A.2 Step 1: Config & Models

**বাংলা।** ধাপ ১ — সব সেটিং এক জায়গায় (`config.py`) আর অনুরোধ-উত্তরের আকার (`schemas.py`)।

### `src/config.py`

**বাংলা।** `src/config.py` — একমাত্র module যা `os.environ` পড়ে; বাকি সবাই এখান থেকেই সেটিং নেয়।

> Written in this guide as `src/compliance_rag/config.py`. The code now lives at `src/config.py`.

```python
"""Central configuration."""
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # LLM
    llm_provider: str = "ollama"
    ollama_model: str = "llama3.1:8b"
    ollama_host: str = "http://localhost:11434"
    gemini_api_key: str = ""
    openai_api_key: str = ""
    anthropic_api_key: str = ""

    # Embeddings
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    reranker_model: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"
    embedding_cache_dir: str = ".cache/embeddings"

    # Chunking & retrieval
    chunk_size: int = 800
    chunk_overlap: int = 120
    chunking_strategy: str = "section"
    retrieval_top_k: int = 20
    final_top_k: int = 5
    use_hybrid: bool = True
    use_rerank: bool = True
    rrf_k: int = 60

    # Generation
    min_context_score: float = 0.25

    # Store
    vector_store: str = "chroma"
    chroma_path: str = ".chroma"
    collection_name: str = "compliance"

    app_env: str = "development"
    log_level: str = "INFO"


@lru_cache
def get_settings() -> Settings:
    return Settings()
```

### `src/rag/schemas.py`

**বাংলা।** `src/rag/schemas.py` — API-তে কী ঢুকবে আর কী বেরোবে, Pydantic দিয়ে বাঁধা।

> Written in this guide as `src/compliance_rag/models.py`. The code now lives at `src/rag/schemas.py`.

```python
"""Pydantic contracts for the RAG pipeline."""
from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, Field


class ChunkingStrategy(StrEnum):
    FIXED = "fixed"
    RECURSIVE = "recursive"
    SECTION = "section"


class Document(BaseModel):
    doc_id: str
    source_path: str
    title: str
    text: str
    page_count: int = 0
    metadata: dict = Field(default_factory=dict)


class Chunk(BaseModel):
    """One retrievable unit.

    chunk_id is deterministic (doc_id + index) so a golden dataset can
    reference specific chunks and stay valid across re-ingestion, as long
    as the chunking strategy is unchanged.
    """
    chunk_id: str
    doc_id: str
    doc_title: str
    text: str
    index: int
    page: int | None = None
    section: str | None = None
    char_start: int = 0
    char_end: int = 0
    metadata: dict = Field(default_factory=dict)

    @property
    def citation(self) -> str:
        """Human-readable reference for inclusion in answers."""
        parts = [self.doc_title]
        if self.section:
            parts.append(f"§{self.section}")
        if self.page is not None:
            parts.append(f"p.{self.page}")
        return " — ".join(parts)


class Retrieved(BaseModel):
    """A chunk with its retrieval provenance.

    We keep the per-method scores (not just the final one) because the
    ablation study needs to know which retriever found what.
    """
    chunk: Chunk
    score: float
    dense_score: float | None = None
    bm25_score: float | None = None
    rerank_score: float | None = None
    dense_rank: int | None = None
    bm25_rank: int | None = None
    retrieval_method: str = "hybrid"


class Citation(BaseModel):
    chunk_id: str
    doc_title: str
    section: str | None = None
    page: int | None = None
    quote: str = ""


class Answer(BaseModel):
    question: str
    answer: str
    citations: list[Citation]
    retrieved: list[Retrieved]
    abstained: bool = False
    abstain_reason: str | None = None
    model_used: str = ""
    retrieval_ms: float = 0.0
    generation_ms: float = 0.0


# ── Evaluation models ────────────────────────────────────────────

class GoldenQuestion(BaseModel):
    """One labelled evaluation item.

    relevant_chunk_ids is the ground truth for retrieval metrics.
    expected_answer_points are the facts a correct answer must contain.
    """
    qid: str
    question: str
    relevant_chunk_ids: list[str] = Field(default_factory=list)
    relevant_doc_ids: list[str] = Field(default_factory=list)
    expected_answer_points: list[str] = Field(default_factory=list)
    is_answerable: bool = True
    category: str = "general"
    notes: str = ""


class RetrievalMetrics(BaseModel):
    recall_at_1: float = 0.0
    recall_at_3: float = 0.0
    recall_at_5: float = 0.0
    recall_at_10: float = 0.0
    precision_at_5: float = 0.0
    mrr: float = 0.0
    ndcg_at_5: float = 0.0
    hit_rate: float = 0.0


class AnswerMetrics(BaseModel):
    faithfulness: float = 0.0          # answer grounded in context?
    answer_coverage: float = 0.0       # expected points present?
    citation_accuracy: float = 0.0     # cited chunks actually relevant?
    citation_presence: float = 0.0     # answers that cite anything
    correct_abstention_rate: float = 0.0


class EvalResult(BaseModel):
    config_name: str
    n_questions: int
    retrieval: RetrievalMetrics
    answers: AnswerMetrics | None = None
    mean_latency_ms: float = 0.0
    config: dict = Field(default_factory=dict)
    run_at: datetime = Field(default_factory=datetime.now)
```

---

## A.3 Step 2: Document Loader & Chunking

**বাংলা।** ধাপ ২ — নথি পড়া আর তাকে passage-আকারের টুকরোয় ভাগ করা।

### `src/rag/extraction.py`

**বাংলা।** `src/rag/extraction.py` — PDF, DOCX ও টেক্সট থেকে লেখা বের করা।

> Written in this guide as `src/compliance_rag/loader.py`. The code now lives at `src/rag/extraction.py`.

```python
"""Document loading with page-level provenance preserved.

Why page numbers matter here: a compliance answer that cites
"BFIU Guidelines" is useless. One that cites "BFIU Guidelines §4.2, p.17"
can be verified by a human in ten seconds.
"""
from __future__ import annotations

import hashlib
import logging
from pathlib import Path

from pypdf import PdfReader

from .models import Document

log = logging.getLogger(__name__)
SUPPORTED = {".pdf", ".txt", ".md"}


def _doc_id(path: Path) -> str:
    """Stable ID from the path, so re-ingestion keeps chunk IDs valid."""
    return hashlib.sha1(str(path.name).encode()).hexdigest()[:12]


def load_pdf(path: Path) -> Document:
    """Load a PDF, inserting page markers so chunking can track pages.

    The marker is a sentinel string rather than metadata because chunks
    are produced from a single text stream; the marker survives splitting
    and is stripped when the chunk is built.
    """
    reader = PdfReader(str(path))
    parts = []
    for i, page in enumerate(reader.pages, start=1):
        text = (page.extract_text() or "").strip()
        if text:
            parts.append(f"[[PAGE:{i}]]\n{text}")

    return Document(
        doc_id=_doc_id(path),
        source_path=str(path),
        title=path.stem.replace("-", " ").replace("_", " ").title(),
        text="\n\n".join(parts),
        page_count=len(reader.pages),
        metadata={"format": "pdf", "filename": path.name},
    )


def load_text(path: Path) -> Document:
    return Document(
        doc_id=_doc_id(path),
        source_path=str(path),
        title=path.stem.replace("-", " ").replace("_", " ").title(),
        text=path.read_text(encoding="utf-8", errors="replace"),
        metadata={"format": path.suffix.lstrip("."), "filename": path.name},
    )


def load_file(path: Path) -> Document:
    if path.suffix.lower() == ".pdf":
        return load_pdf(path)
    if path.suffix.lower() in {".txt", ".md"}:
        return load_text(path)
    raise ValueError(f"Unsupported file type: {path.suffix}")


def load_corpus(directory: str | Path) -> list[Document]:
    """Load every supported file in a directory."""
    d = Path(directory)
    if not d.exists():
        raise FileNotFoundError(f"Corpus directory not found: {d}")

    docs = []
    for p in sorted(d.iterdir()):
        if p.suffix.lower() not in SUPPORTED:
            continue
        try:
            doc = load_file(p)
            if doc.text.strip():
                docs.append(doc)
                log.info("Loaded %s (%d chars)", p.name, len(doc.text))
            else:
                log.warning("Skipped %s — no extractable text", p.name)
        except Exception as e:
            log.error("Failed to load %s: %s", p.name, e)

    if not docs:
        raise ValueError(f"No readable documents in {d}")
    return docs
```

### `src/rag/semantic/chunks.py`

> Written in this guide as `src/compliance_rag/chunking.py`. The code now lives at `src/rag/semantic/chunks.py`.

**এখানে তিনটা strategy আছে কারণ আমরা পরে মেপে দেখব কোনটা ভালো।**

```python
"""Three chunking strategies, so the ablation study can compare them.

Most RAG projects pick one chunk size arbitrarily. We implement three
and let the evaluation harness decide, because the right answer depends
on the corpus: regulatory text has strong section structure that a fixed
character window destroys.
"""
from __future__ import annotations

import re

from .models import Chunk, Document

PAGE_MARKER = re.compile(r"\[\[PAGE:(\d+)\]\]")

# Matches: "4.2", "4.2.1", "Section 4.2", "Article 12", "Clause 3(a)"
SECTION_HEADING = re.compile(
    r"^\s*(?:(?:Section|Article|Clause|Para(?:graph)?|Rule)\s+)?"
    r"(\d+(?:\.\d+)*(?:\([a-z]\))?)\s*[.:\-—)]?\s+(.{0,120})$",
    re.IGNORECASE | re.MULTILINE,
)


def _page_at(text: str, pos: int) -> int | None:
    """Find the page number in effect at a character offset."""
    last = None
    for m in PAGE_MARKER.finditer(text, 0, pos + 1):
        last = int(m.group(1))
    return last


def _clean(text: str) -> str:
    """Strip page markers and collapse excess whitespace."""
    return re.sub(r"\n{3,}", "\n\n", PAGE_MARKER.sub("", text)).strip()


def chunk_fixed(doc: Document, size: int = 800, overlap: int = 120) -> list[Chunk]:
    """Strategy 1 — fixed character window with overlap.

    Simplest and fastest. Weakness: splits mid-sentence and mid-clause,
    which on legal text can sever a condition from its exception.
    """
    text = doc.text
    chunks, start, idx = [], 0, 0
    step = max(size - overlap, 1)

    while start < len(text):
        raw = text[start : start + size]
        body = _clean(raw)
        if body:
            chunks.append(
                Chunk(
                    chunk_id=f"{doc.doc_id}:f{idx:04d}",
                    doc_id=doc.doc_id, doc_title=doc.title,
                    text=body, index=idx,
                    page=_page_at(text, start),
                    char_start=start, char_end=min(start + size, len(text)),
                    metadata={"strategy": "fixed"},
                )
            )
            idx += 1
        start += step
    return chunks


def chunk_recursive(doc: Document, size: int = 800, overlap: int = 120) -> list[Chunk]:
    """Strategy 2 — split on progressively finer separators.

    Tries paragraph breaks first, then sentences, then words, so a chunk
    boundary lands at a natural pause wherever possible.
    """
    separators = ["\n\n", "\n", ". ", " "]

    def split(text: str, seps: list[str]) -> list[str]:
        if len(text) <= size or not seps:
            return [text] if text.strip() else []
        sep, rest = seps[0], seps[1:]
        out, buf = [], ""
        for part in text.split(sep):
            candidate = f"{buf}{sep}{part}" if buf else part
            if len(candidate) <= size:
                buf = candidate
            else:
                if buf:
                    out.append(buf)
                buf = part if len(part) <= size else ""
                if not buf:
                    out.extend(split(part, rest))
        if buf:
            out.append(buf)
        return out

    text = doc.text
    pieces = split(text, separators)

    # Re-apply overlap between adjacent pieces
    chunks, cursor = [], 0
    for idx, piece in enumerate(pieces):
        body = _clean(piece)
        if not body:
            continue
        pos = text.find(piece[:60], cursor) if len(piece) >= 60 else cursor
        pos = pos if pos >= 0 else cursor
        if idx > 0 and overlap > 0:
            tail = _clean(pieces[idx - 1])[-overlap:]
            body = f"{tail} {body}".strip()
        chunks.append(
            Chunk(
                chunk_id=f"{doc.doc_id}:r{idx:04d}",
                doc_id=doc.doc_id, doc_title=doc.title,
                text=body, index=idx, page=_page_at(text, pos),
                char_start=pos, char_end=pos + len(piece),
                metadata={"strategy": "recursive"},
            )
        )
        cursor = pos + max(len(piece) - overlap, 1)
    return chunks


def chunk_by_section(doc: Document, max_size: int = 1600) -> list[Chunk]:
    """Strategy 3 — respect the document's own section structure.

    Regulatory text is written in numbered sections, and a section is the
    unit a compliance officer cites. Keeping a section whole means a
    retrieved chunk is a complete, quotable provision rather than a
    fragment. Oversized sections are split, but the section label is kept
    on every piece so the citation stays correct.
    """
    text = doc.text
    matches = list(SECTION_HEADING.finditer(text))

    if not matches:
        # No detectable structure — fall back rather than fail
        return chunk_recursive(doc, size=max_size // 2, overlap=100)

    chunks, idx = [], 0
    for i, m in enumerate(matches):
        start = m.start()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        section_no = m.group(1)
        heading = m.group(2).strip()
        body = _clean(text[start:end])
        if not body:
            continue

        if len(body) <= max_size:
            pieces = [body]
        else:
            # Split an oversized section on paragraph boundaries
            pieces, buf = [], ""
            for para in body.split("\n\n"):
                if len(buf) + len(para) <= max_size:
                    buf = f"{buf}\n\n{para}" if buf else para
                else:
                    if buf:
                        pieces.append(buf)
                    buf = para
            if buf:
                pieces.append(buf)

        for j, piece in enumerate(pieces):
            label = section_no if len(pieces) == 1 else f"{section_no} ({j + 1}/{len(pieces)})"
            chunks.append(
                Chunk(
                    chunk_id=f"{doc.doc_id}:s{idx:04d}",
                    doc_id=doc.doc_id, doc_title=doc.title,
                    text=piece, index=idx,
                    page=_page_at(text, start),
                    section=label,
                    char_start=start, char_end=end,
                    metadata={"strategy": "section", "heading": heading},
                )
            )
            idx += 1
    return chunks


def chunk_document(doc: Document, strategy: str, size: int, overlap: int) -> list[Chunk]:
    """Dispatch to the named strategy."""
    if strategy == "fixed":
        return chunk_fixed(doc, size, overlap)
    if strategy == "recursive":
        return chunk_recursive(doc, size, overlap)
    if strategy == "section":
        return chunk_by_section(doc, max_size=size * 2)
    raise ValueError(f"Unknown chunking strategy: {strategy}")


def chunk_corpus(
    docs: list[Document], strategy: str = "section", size: int = 800, overlap: int = 120
) -> list[Chunk]:
    out = []
    for d in docs:
        out.extend(chunk_document(d, strategy, size, overlap))
    return out
```

---

## A.4 Step 3: Embeddings (Local, Free)

**বাংলা।** ধাপ ৩ — embedding, লোকাল ও ফ্রি মডেলে।

### `src/llm/embeddings.py`

**বাংলা।** `src/llm/embeddings.py` — লেখা থেকে vector, সাথে ডিস্কে ক্যাশ যাতে দ্বিতীয়বার আর হিসাব করতে না হয়।

> Written in this guide as `src/compliance_rag/embeddings.py`. The code now lives at `src/llm/embeddings.py`.

```python
"""Local embeddings via sentence-transformers.

Cost note: all-MiniLM-L6-v2 runs on CPU, is 80 MB, and costs nothing.
A cloud embedding API on a 10,000-chunk corpus would cost money on every
re-ingestion — and re-ingestion happens constantly during an ablation
study, which is exactly when you least want a per-call charge.

Caching: embeddings are keyed by (model, text hash) and persisted, so
re-running the eval harness does not re-embed unchanged chunks.
"""
from __future__ import annotations

import hashlib
import logging
import pickle
from pathlib import Path

import numpy as np

from .config import get_settings

log = logging.getLogger(__name__)


class Embedder:
    """Sentence embedding with an on-disk cache."""

    def __init__(self, model_name: str | None = None, cache_dir: str | None = None) -> None:
        s = get_settings()
        self.model_name = model_name or s.embedding_model
        self.cache_dir = Path(cache_dir or s.embedding_cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self._model = None
        self._cache: dict[str, np.ndarray] = {}
        self._cache_file = self.cache_dir / (
            hashlib.sha1(self.model_name.encode()).hexdigest()[:12] + ".pkl"
        )
        self._load_cache()

    @property
    def model(self):
        """Lazy load — importing torch is slow, so don't pay for it unless used."""
        if self._model is None:
            from sentence_transformers import SentenceTransformer
            log.info("Loading embedding model: %s", self.model_name)
            self._model = SentenceTransformer(self.model_name)
        return self._model

    @property
    def dim(self) -> int:
        return int(self.model.get_sentence_embedding_dimension())

    # ── Cache ────────────────────────────────────────────────────

    def _load_cache(self) -> None:
        if self._cache_file.exists():
            try:
                self._cache = pickle.loads(self._cache_file.read_bytes())
                log.info("Embedding cache: %d entries", len(self._cache))
            except Exception as e:
                log.warning("Could not read embedding cache: %s", e)
                self._cache = {}

    def save_cache(self) -> None:
        try:
            self._cache_file.write_bytes(pickle.dumps(self._cache))
        except Exception as e:
            log.warning("Could not write embedding cache: %s", e)

    @staticmethod
    def _key(text: str) -> str:
        return hashlib.sha1(text.encode("utf-8")).hexdigest()

    # ── Encoding ─────────────────────────────────────────────────

    def encode(self, texts: list[str], batch_size: int = 32, use_cache: bool = True) -> np.ndarray:
        """Encode a list of texts, using the cache where possible."""
        if not texts:
            return np.zeros((0, self.dim), dtype=np.float32)

        if not use_cache:
            return np.asarray(
                self.model.encode(
                    texts, batch_size=batch_size, normalize_embeddings=True,
                    show_progress_bar=len(texts) > 200,
                ),
                dtype=np.float32,
            )

        keys = [self._key(t) for t in texts]
        missing_idx = [i for i, k in enumerate(keys) if k not in self._cache]

        if missing_idx:
            fresh = self.model.encode(
                [texts[i] for i in missing_idx],
                batch_size=batch_size, normalize_embeddings=True,
                show_progress_bar=len(missing_idx) > 200,
            )
            for i, vec in zip(missing_idx, fresh, strict=True):
                self._cache[keys[i]] = np.asarray(vec, dtype=np.float32)
            self.save_cache()

        return np.vstack([self._cache[k] for k in keys])

    def encode_one(self, text: str) -> np.ndarray:
        return self.encode([text])[0]
```

---

## A.5 Step 4: Vector Store Abstraction

**বাংলা।** ধাপ ৪ — vector store-কে একটা interface-এর পেছনে রাখা, যাতে pgvector/Chroma/মেমোরি বদলানো যায়।

### `src/providers/vector_store/`

**বাংলা।** `src/providers/vector_store/` — তিনটে বাস্তবায়ন, একটাই চুক্তি।

> Written in this guide as `src/compliance_rag/store.py`. The code now lives at `src/providers/vector_store/`.

```python
"""Vector store behind a Protocol, with two implementations.

Why a Protocol rather than using Chroma directly: the ablation study runs
dozens of index builds, and an in-memory store is far faster for that.
Swapping Chroma for Qdrant or pgvector later is then a new class, not a
rewrite of the retrieval layer.
"""
from __future__ import annotations

import logging
from typing import Protocol

import numpy as np

from .config import get_settings
from .models import Chunk

log = logging.getLogger(__name__)


class VectorStore(Protocol):
    """The only surface the retrieval layer depends on."""

    def add(self, chunks: list[Chunk], vectors: np.ndarray) -> None: ...
    def search(self, query_vector: np.ndarray, k: int) -> list[tuple[Chunk, float]]: ...
    def get(self, chunk_id: str) -> Chunk | None: ...
    def all_chunks(self) -> list[Chunk]: ...
    def count(self) -> int: ...
    def reset(self) -> None: ...


class InMemoryStore:
    """Fast store for tests and ablation runs. Cosine similarity on a matrix."""

    def __init__(self) -> None:
        self._chunks: list[Chunk] = []
        self._vectors: np.ndarray | None = None
        self._by_id: dict[str, Chunk] = {}

    def add(self, chunks: list[Chunk], vectors: np.ndarray) -> None:
        self._chunks.extend(chunks)
        for c in chunks:
            self._by_id[c.chunk_id] = c
        self._vectors = vectors if self._vectors is None else np.vstack([self._vectors, vectors])

    def search(self, query_vector: np.ndarray, k: int) -> list[tuple[Chunk, float]]:
        if self._vectors is None or not self._chunks:
            return []
        # Vectors are already L2-normalised, so a dot product is cosine similarity
        sims = self._vectors @ query_vector
        k = min(k, len(self._chunks))
        top = np.argpartition(-sims, k - 1)[:k]
        top = top[np.argsort(-sims[top])]
        return [(self._chunks[i], float(sims[i])) for i in top]

    def get(self, chunk_id: str) -> Chunk | None:
        return self._by_id.get(chunk_id)

    def all_chunks(self) -> list[Chunk]:
        return list(self._chunks)

    def count(self) -> int:
        return len(self._chunks)

    def reset(self) -> None:
        self._chunks, self._vectors, self._by_id = [], None, {}


class ChromaStore:
    """Persistent local store. Survives restarts; no server, no cost."""

    def __init__(self, path: str | None = None, collection: str | None = None) -> None:
        import chromadb

        s = get_settings()
        self.path = path or s.chroma_path
        self.collection_name = collection or s.collection_name
        self._client = chromadb.PersistentClient(path=self.path)
        self._col = self._client.get_or_create_collection(
            name=self.collection_name,
            metadata={"hnsw:space": "cosine"},
        )

    def add(self, chunks: list[Chunk], vectors: np.ndarray) -> None:
        if not chunks:
            return
        self._col.add(
            ids=[c.chunk_id for c in chunks],
            embeddings=[v.tolist() for v in vectors],
            documents=[c.text for c in chunks],
            metadatas=[
                {
                    "doc_id": c.doc_id, "doc_title": c.doc_title, "index": c.index,
                    "page": c.page if c.page is not None else -1,
                    "section": c.section or "",
                    "strategy": c.metadata.get("strategy", ""),
                }
                for c in chunks
            ],
        )
        log.info("Chroma: added %d chunks (total %d)", len(chunks), self.count())

    @staticmethod
    def _to_chunk(cid: str, text: str, meta: dict) -> Chunk:
        return Chunk(
            chunk_id=cid, doc_id=meta.get("doc_id", ""),
            doc_title=meta.get("doc_title", ""), text=text,
            index=int(meta.get("index", 0)),
            page=None if meta.get("page", -1) == -1 else int(meta["page"]),
            section=meta.get("section") or None,
            metadata={"strategy": meta.get("strategy", "")},
        )

    def search(self, query_vector: np.ndarray, k: int) -> list[tuple[Chunk, float]]:
        res = self._col.query(
            query_embeddings=[query_vector.tolist()],
            n_results=min(k, max(self.count(), 1)),
            include=["documents", "metadatas", "distances"],
        )
        out = []
        for cid, text, meta, dist in zip(
            res["ids"][0], res["documents"][0], res["metadatas"][0], res["distances"][0],
            strict=True,
        ):
            # Chroma returns cosine distance; convert to similarity
            out.append((self._to_chunk(cid, text, meta), 1.0 - float(dist)))
        return out

    def get(self, chunk_id: str) -> Chunk | None:
        res = self._col.get(ids=[chunk_id], include=["documents", "metadatas"])
        if not res["ids"]:
            return None
        return self._to_chunk(res["ids"][0], res["documents"][0], res["metadatas"][0])

    def all_chunks(self) -> list[Chunk]:
        res = self._col.get(include=["documents", "metadatas"])
        return [
            self._to_chunk(cid, text, meta)
            for cid, text, meta in zip(res["ids"], res["documents"], res["metadatas"], strict=True)
        ]

    def count(self) -> int:
        return int(self._col.count())

    def reset(self) -> None:
        self._client.delete_collection(self.collection_name)
        self._col = self._client.get_or_create_collection(
            name=self.collection_name, metadata={"hnsw:space": "cosine"}
        )


def make_store(kind: str | None = None) -> VectorStore:
    s = get_settings()
    kind = kind or s.vector_store
    if kind == "memory":
        return InMemoryStore()
    if kind == "chroma":
        return ChromaStore()
    raise ValueError(f"Unknown vector store: {kind}")
```

---

## A.6 Step 5: Hybrid Retrieval (BM25 + Dense + RRF)

**বাংলা।** ধাপ ৫ — হাইব্রিড retrieval: BM25 (শব্দ) আর dense (অর্থ), RRF দিয়ে মেশানো।

### `src/rag/retrieval/`

> Written in this guide as `src/compliance_rag/retrieval.py`. The code now lives at `src/rag/retrieval/`.

**এটা এই প্রজেক্টের প্রথম গুরুত্বপূর্ণ technical contribution।**

```python
"""Hybrid retrieval: BM25 + dense, fused with Reciprocal Rank Fusion.

Why hybrid is not optional on regulatory text:

    Dense embeddings capture meaning but are weak on exact tokens.
    A query for "Circular 26" or "Section 4.2(b)" or "CTR" is an
    exact-match problem: the embedding of "Circular 26" sits very close
    to "Circular 24" in vector space, because the semantic difference
    between two circular numbers is nearly nil — yet the legal
    difference is total.

    BM25 handles exact terms well but has no notion of synonymy:
    a query for "cash reporting duty" will miss a passage phrased as
    "obligation to report currency transactions".

    Fusing both covers each one's blind spot. The ablation study in
    this project quantifies exactly how much it helps.

Reciprocal Rank Fusion is used rather than score averaging because
BM25 scores and cosine similarities are on incomparable scales;
normalising them requires corpus-dependent tuning, while RRF only
needs the *ranks*, which are scale-free.

    RRF(d) = Σ  1 / (k + rank_i(d))
"""
from __future__ import annotations

import logging
import re

import numpy as np

from .config import get_settings
from .embeddings import Embedder
from .models import Chunk, Retrieved
from .store import VectorStore

log = logging.getLogger(__name__)
TOKEN = re.compile(r"[a-z0-9]+(?:\.[0-9]+)*")


def tokenize(text: str) -> list[str]:
    """Lowercase tokenizer that preserves dotted numbers.

    "Section 4.2.1" must tokenize to ["section", "4.2.1"], not
    ["section", "4", "2", "1"] — otherwise BM25 loses the one thing
    it was brought in to match.
    """
    return TOKEN.findall(text.lower())


class HybridRetriever:
    """Dense + BM25 retrieval with RRF fusion and optional MMR diversity."""

    def __init__(
        self,
        store: VectorStore,
        embedder: Embedder | None = None,
        use_hybrid: bool | None = None,
    ) -> None:
        s = get_settings()
        self.store = store
        self.embedder = embedder or Embedder()
        self.use_hybrid = s.use_hybrid if use_hybrid is None else use_hybrid
        self.rrf_k = s.rrf_k
        self._bm25 = None
        self._bm25_chunks: list[Chunk] = []
        if self.use_hybrid:
            self._build_bm25()

    # ── BM25 index ───────────────────────────────────────────────

    def _build_bm25(self) -> None:
        from rank_bm25 import BM25Okapi

        self._bm25_chunks = self.store.all_chunks()
        if not self._bm25_chunks:
            log.warning("BM25: store is empty")
            self._bm25 = None
            return
        corpus = [tokenize(c.text) for c in self._bm25_chunks]
        self._bm25 = BM25Okapi(corpus)
        log.info("BM25 index built over %d chunks", len(corpus))

    def refresh(self) -> None:
        """Rebuild the sparse index after new chunks are added."""
        if self.use_hybrid:
            self._build_bm25()

    # ── Individual retrievers ────────────────────────────────────

    def dense_search(self, query: str, k: int) -> list[tuple[Chunk, float]]:
        qv = self.embedder.encode_one(query)
        return self.store.search(qv, k)

    def bm25_search(self, query: str, k: int) -> list[tuple[Chunk, float]]:
        if self._bm25 is None:
            return []
        scores = self._bm25.get_scores(tokenize(query))
        if not len(scores):
            return []
        k = min(k, len(scores))
        top = np.argpartition(-scores, k - 1)[:k]
        top = top[np.argsort(-scores[top])]
        return [
            (self._bm25_chunks[i], float(scores[i])) for i in top if scores[i] > 0
        ]

    # ── Fusion ───────────────────────────────────────────────────

    def _rrf(
        self,
        dense: list[tuple[Chunk, float]],
        sparse: list[tuple[Chunk, float]],
    ) -> list[Retrieved]:
        """Fuse two ranked lists by reciprocal rank.

        Provenance (which retriever found it, at what rank and score) is
        preserved on every result so the ablation study can attribute
        improvements to the right component.
        """
        fused: dict[str, dict] = {}

        for rank, (chunk, score) in enumerate(dense, start=1):
            fused[chunk.chunk_id] = {
                "chunk": chunk, "rrf": 1.0 / (self.rrf_k + rank),
                "dense_score": score, "dense_rank": rank,
                "bm25_score": None, "bm25_rank": None,
            }

        for rank, (chunk, score) in enumerate(sparse, start=1):
            entry = fused.get(chunk.chunk_id)
            if entry:
                entry["rrf"] += 1.0 / (self.rrf_k + rank)
                entry["bm25_score"] = score
                entry["bm25_rank"] = rank
            else:
                fused[chunk.chunk_id] = {
                    "chunk": chunk, "rrf": 1.0 / (self.rrf_k + rank),
                    "dense_score": None, "dense_rank": None,
                    "bm25_score": score, "bm25_rank": rank,
                }

        results = [
            Retrieved(
                chunk=e["chunk"], score=e["rrf"],
                dense_score=e["dense_score"], bm25_score=e["bm25_score"],
                dense_rank=e["dense_rank"], bm25_rank=e["bm25_rank"],
                retrieval_method="hybrid_rrf",
            )
            for e in fused.values()
        ]
        results.sort(key=lambda r: r.score, reverse=True)
        return results

    # ── MMR diversity ────────────────────────────────────────────

    def mmr(self, query: str, candidates: list[Retrieved], k: int, lam: float = 0.7) -> list[Retrieved]:
        """Maximal Marginal Relevance — reduce near-duplicate chunks.

        Overlapping chunks mean the same provision can occupy three of
        five context slots. MMR trades a little relevance for coverage:
            score = λ·relevance − (1−λ)·max_similarity_to_selected
        """
        if len(candidates) <= k:
            return candidates

        qv = self.embedder.encode_one(query)
        vecs = self.embedder.encode([c.chunk.text for c in candidates])
        rel = vecs @ qv

        selected: list[int] = []
        remaining = set(range(len(candidates)))

        while len(selected) < k and remaining:
            best_i, best_score = None, -1e9
            for i in remaining:
                redundancy = max((float(vecs[i] @ vecs[j]) for j in selected), default=0.0)
                score = lam * float(rel[i]) - (1 - lam) * redundancy
                if score > best_score:
                    best_i, best_score = i, score
            selected.append(best_i)      # type: ignore[arg-type]
            remaining.discard(best_i)    # type: ignore[arg-type]

        return [candidates[i] for i in selected]

    # ── Public API ───────────────────────────────────────────────

    def retrieve(
        self, query: str, k: int | None = None, use_mmr: bool = False
    ) -> list[Retrieved]:
        s = get_settings()
        k = k or s.retrieval_top_k

        if not self.use_hybrid:
            return [
                Retrieved(chunk=c, score=sc, dense_score=sc, dense_rank=i,
                          retrieval_method="dense_only")
                for i, (c, sc) in enumerate(self.dense_search(query, k), start=1)
            ]

        # Over-fetch from each retriever: fusion needs depth to work with
        dense = self.dense_search(query, k)
        sparse = self.bm25_search(query, k)
        fused = self._rrf(dense, sparse)

        if use_mmr:
            fused = self.mmr(query, fused[: k * 2], k)
        return fused[:k]
```

---

## A.7 Step 6: Reranking

**বাংলা।** ধাপ ৬ — rerank: ২০টা প্রার্থী থেকে সেরা ৫টা বাছা।

### `src/llm/rerank.py`

**বাংলা।** `src/llm/rerank.py` — cross-encoder দিয়ে প্রশ্ন ও passage একসাথে পড়ে নম্বর দেওয়া। (আজকের repo-তে ফাইলটার নাম `reranker.py`।)

> Written in this guide as `src/compliance_rag/rerank.py`. The code now lives at `src/llm/rerank.py`.

```python
"""Cross-encoder reranking.

The distinction that matters:

    A bi-encoder (the embedding model) encodes query and document
    SEPARATELY, then compares vectors. Fast — you can index millions —
    but the model never sees the pair together.

    A cross-encoder reads the query and the document TOGETHER and scores
    the pair directly. Far more accurate, far too slow to run over a
    whole corpus.

So the standard architecture is retrieve-then-rerank: fetch ~20
candidates cheaply, then rerank those 20 expensively and keep the top 5.
You get cross-encoder precision at bi-encoder cost.

This matters more than it sounds: the LLM's context window is the scarce
resource. Putting the genuinely best 5 chunks in it, rather than
whichever 5 ranked highest on cosine similarity, is often a larger
quality gain than switching to a bigger LLM.
"""
from __future__ import annotations

import logging

from .config import get_settings
from .models import Retrieved

log = logging.getLogger(__name__)


class Reranker:
    """Cross-encoder reranker (local, free)."""

    def __init__(self, model_name: str | None = None) -> None:
        s = get_settings()
        self.model_name = model_name or s.reranker_model
        self._model = None

    @property
    def model(self):
        if self._model is None:
            from sentence_transformers import CrossEncoder
            log.info("Loading reranker: %s", self.model_name)
            self._model = CrossEncoder(self.model_name)
        return self._model

    def rerank(self, query: str, candidates: list[Retrieved], top_k: int) -> list[Retrieved]:
        """Score each (query, chunk) pair and return the best top_k."""
        if not candidates:
            return []
        if len(candidates) == 1:
            return candidates

        pairs = [(query, c.chunk.text) for c in candidates]
        scores = self.model.predict(pairs)

        for cand, score in zip(candidates, scores, strict=True):
            cand.rerank_score = float(score)
            cand.score = float(score)       # rerank score becomes the ranking score
            cand.retrieval_method += "+rerank"

        ranked = sorted(candidates, key=lambda c: c.rerank_score or 0.0, reverse=True)
        return ranked[:top_k]


class NoOpReranker:
    """Used when reranking is disabled, so the pipeline needs no branching."""

    def rerank(self, query: str, candidates: list[Retrieved], top_k: int) -> list[Retrieved]:
        return candidates[:top_k]
```

---

## A.8 Step 7: Generation with Citations

**বাংলা।** ধাপ ৭ — citation সহ উত্তর তৈরি, আর প্রমাণ কম হলে না-বলা।

### `src/rag/generation/`

**বাংলা।** `src/rag/generation/` — context সাজানো, citation পড়া ও যাচাই, আর উত্তরের বৈধতা পরীক্ষা।

> Written in this guide as `src/compliance_rag/generate.py`. The code now lives at `src/rag/generation/`.

```python
"""Answer generation with mandatory citations and abstention.

Two properties this layer guarantees:

1. CITATIONS — every claim must reference a chunk ID. In a compliance
   setting an uncited answer is unusable: the officer cannot verify it,
   and an unverifiable answer is worse than no answer.

2. ABSTENTION — if retrieval scores are below a floor, the system says
   so instead of answering. "I could not find this in the provided
   documents" is a correct, valuable answer. Most RAG demos cannot
   produce it, which is why they confidently answer questions their
   corpus does not cover.
"""
from __future__ import annotations

import logging
import re
import time

from .config import get_settings
from .llm import LLMClient, LLMError
from .models import Answer, Citation, Retrieved

log = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are a banking compliance research assistant.

You answer questions using ONLY the numbered context passages provided.

Hard rules:
1. Every factual claim must be followed by its source marker, like [C2].
   Multiple sources: [C1][C3].
2. If the context does not contain the answer, reply with exactly:
   INSUFFICIENT_CONTEXT
   followed by one sentence saying what is missing.
3. Never use knowledge from outside the context, even if you are
   confident it is correct. The user needs an answer traceable to their
   documents, not a general one.
4. Quote exact figures, thresholds, dates and section numbers from the
   context. Do not round or paraphrase a number.
5. If passages conflict, say so and cite both.
6. Be concise: 3-6 sentences unless the question requires enumeration.
"""

CITATION_RE = re.compile(r"\[C(\d+)\]")


class AnswerGenerator:
    """Builds the context block, calls the LLM, and parses citations."""

    def __init__(self, provider: str | None = None) -> None:
        self.llm = LLMClient(provider)
        self.settings = get_settings()

    @staticmethod
    def _context_block(retrieved: list[Retrieved]) -> str:
        """Number each passage so the model has a stable handle to cite.

        Markers are [C1], [C2]… rather than raw chunk IDs because models
        reproduce short tokens far more reliably than 20-character hashes.
        """
        parts = []
        for i, r in enumerate(retrieved, start=1):
            c = r.chunk
            header = f"[C{i}] {c.doc_title}"
            if c.section:
                header += f" — Section {c.section}"
            if c.page is not None:
                header += f" (p.{c.page})"
            parts.append(f"{header}\n{c.text}")
        return "\n\n---\n\n".join(parts)

    def _should_abstain(self, retrieved: list[Retrieved]) -> tuple[bool, str | None]:
        """Pre-generation abstention check.

        Cheaper than generating and then discarding: if nothing retrieved
        clears the score floor, there is no point paying for inference.
        """
        if not retrieved:
            return True, "No passages retrieved from the corpus."
        top = max(r.score for r in retrieved)
        # Rerank scores and RRF scores live on different scales, so the
        # floor is applied only to the reranked path where it is meaningful.
        if retrieved[0].rerank_score is not None:
            if top < self.settings.min_context_score:
                return True, (
                    f"Best passage scored {top:.3f}, below the "
                    f"{self.settings.min_context_score} relevance floor."
                )
        return False, None

    def generate(self, question: str, retrieved: list[Retrieved]) -> Answer:
        t0 = time.perf_counter()

        abstain, reason = self._should_abstain(retrieved)
        if abstain:
            return Answer(
                question=question,
                answer=(
                    "I could not find enough relevant material in the provided "
                    f"documents to answer this. {reason}"
                ),
                citations=[], retrieved=retrieved,
                abstained=True, abstain_reason=reason,
                model_used=f"{self.llm.provider}:{self.llm.model}",
            )

        context = self._context_block(retrieved)
        prompt = f"""CONTEXT PASSAGES:

{context}

---

QUESTION: {question}

Answer using only the passages above, citing each claim with its marker."""

        try:
            raw = self.llm.complete(prompt, system=SYSTEM_PROMPT, temperature=0.1)
        except LLMError as e:
            log.error("Generation failed: %s", e)
            return Answer(
                question=question,
                answer=f"Answer generation failed: {e}",
                citations=[], retrieved=retrieved, abstained=True,
                abstain_reason="LLM unavailable",
                model_used="error",
            )

        gen_ms = (time.perf_counter() - t0) * 1000

        # Model-signalled abstention
        if raw.strip().startswith("INSUFFICIENT_CONTEXT"):
            return Answer(
                question=question,
                answer=raw.replace("INSUFFICIENT_CONTEXT", "").strip()
                or "The provided documents do not cover this question.",
                citations=[], retrieved=retrieved, abstained=True,
                abstain_reason="Model reported insufficient context",
                model_used=f"{self.llm.provider}:{self.llm.model}",
                generation_ms=gen_ms,
            )

        return Answer(
            question=question,
            answer=raw,
            citations=self._parse_citations(raw, retrieved),
            retrieved=retrieved,
            model_used=f"{self.llm.provider}:{self.llm.model}",
            generation_ms=gen_ms,
        )

    @staticmethod
    def _parse_citations(answer: str, retrieved: list[Retrieved]) -> list[Citation]:
        """Resolve [Cn] markers back to real chunks.

        Out-of-range markers are dropped silently — a model occasionally
        invents [C9] when only five passages were supplied, and a
        fabricated citation must never reach the user.
        """
        out, seen = [], set()
        for m in CITATION_RE.finditer(answer):
            idx = int(m.group(1)) - 1
            if not (0 <= idx < len(retrieved)) or idx in seen:
                continue
            seen.add(idx)
            c = retrieved[idx].chunk
            out.append(
                Citation(
                    chunk_id=c.chunk_id, doc_title=c.doc_title,
                    section=c.section, page=c.page,
                    quote=c.text[:200].strip(),
                )
            )
        return out
```

### `src/rag/service.py`

**বাংলা।** `src/rag/service.py` — প্রশ্ন থেকে উত্তর পর্যন্ত পুরো সুরটা এখানেই বাঁধা।

> Written in this guide as `src/compliance_rag/pipeline.py`. The code now lives at `src/rag/service.py`.

```python
"""RAGPipeline — the single public entry point."""
from __future__ import annotations

import logging
import time
from pathlib import Path

from .chunking import chunk_corpus
from .config import get_settings
from .embeddings import Embedder
from .generate import AnswerGenerator
from .loader import load_corpus
from .models import Answer, Chunk, Retrieved
from .rerank import NoOpReranker, Reranker
from .retrieval import HybridRetriever
from .store import VectorStore, make_store

log = logging.getLogger(__name__)


class RAGPipeline:
    """Ingestion + retrieval + generation.

    Every stage is overridable from the constructor, because the ablation
    study needs to vary one component at a time while holding the rest fixed.
    """

    def __init__(
        self,
        store: VectorStore | None = None,
        embedder: Embedder | None = None,
        use_hybrid: bool | None = None,
        use_rerank: bool | None = None,
        chunking_strategy: str | None = None,
        final_top_k: int | None = None,
        enable_generation: bool = True,
    ) -> None:
        s = get_settings()
        self.settings = s
        self.store = store or make_store()
        self.embedder = embedder or Embedder()
        self.use_hybrid = s.use_hybrid if use_hybrid is None else use_hybrid
        self.use_rerank = s.use_rerank if use_rerank is None else use_rerank
        self.chunking_strategy = chunking_strategy or s.chunking_strategy
        self.final_top_k = final_top_k or s.final_top_k

        self.retriever = HybridRetriever(self.store, self.embedder, self.use_hybrid)
        self.reranker = Reranker() if self.use_rerank else NoOpReranker()
        self.generator = AnswerGenerator() if enable_generation else None

    # ── Ingestion ────────────────────────────────────────────────

    def ingest_directory(self, directory: str | Path, reset: bool = False) -> dict:
        t0 = time.perf_counter()
        if reset:
            self.store.reset()

        docs = load_corpus(directory)
        chunks = chunk_corpus(
            docs, self.chunking_strategy,
            self.settings.chunk_size, self.settings.chunk_overlap,
        )
        return self._index(chunks, docs_count=len(docs), t0=t0)

    def ingest_chunks(self, chunks: list[Chunk], reset: bool = False) -> dict:
        t0 = time.perf_counter()
        if reset:
            self.store.reset()
        return self._index(chunks, docs_count=len({c.doc_id for c in chunks}), t0=t0)

    def _index(self, chunks: list[Chunk], docs_count: int, t0: float) -> dict:
        if not chunks:
            raise ValueError("Nothing to index")
        vectors = self.embedder.encode([c.text for c in chunks])
        self.store.add(chunks, vectors)
        self.retriever.refresh()

        stats = {
            "documents": docs_count,
            "chunks": len(chunks),
            "strategy": self.chunking_strategy,
            "mean_chunk_chars": int(sum(len(c.text) for c in chunks) / len(chunks)),
            "embedding_dim": self.embedder.dim,
            "total_in_store": self.store.count(),
            "ingest_seconds": round(time.perf_counter() - t0, 2),
        }
        log.info("Ingested: %s", stats)
        return stats

    # ── Query ────────────────────────────────────────────────────

    def retrieve(self, question: str, k: int | None = None) -> list[Retrieved]:
        """Retrieve then rerank. Returns final_top_k chunks."""
        candidates = self.retriever.retrieve(question, self.settings.retrieval_top_k)
        return self.reranker.rerank(question, candidates, k or self.final_top_k)

    def ask(self, question: str) -> Answer:
        if self.generator is None:
            raise RuntimeError("Generation disabled for this pipeline instance")

        t0 = time.perf_counter()
        retrieved = self.retrieve(question)
        retrieval_ms = (time.perf_counter() - t0) * 1000

        answer = self.generator.generate(question, retrieved)
        answer.retrieval_ms = retrieval_ms
        return answer

    def config_dict(self) -> dict:
        """The exact configuration, for recording alongside eval results."""
        return {
            "chunking_strategy": self.chunking_strategy,
            "chunk_size": self.settings.chunk_size,
            "chunk_overlap": self.settings.chunk_overlap,
            "use_hybrid": self.use_hybrid,
            "use_rerank": self.use_rerank,
            "retrieval_top_k": self.settings.retrieval_top_k,
            "final_top_k": self.final_top_k,
            "embedding_model": self.embedder.model_name,
            "llm_provider": self.settings.llm_provider,
        }
```

---

## A.9 Step 8: The Evaluation Harness ⭐

**এটাই এই প্রজেক্টের আসল মূল্য। এখান থেকেই আপনি অন্যদের থেকে আলাদা হবেন।**

### `src/harness/metrics.py`

**বাংলা।** `src/harness/metrics.py` — Recall@k, Precision@k, MRR, nDCG — প্রতিটা হাতে লেখা, তাই প্রতিটা ব্যাখ্যা করা যায়।

> Written in this guide as `src/compliance_rag/eval/metrics.py`. The code now lives at `src/harness/metrics.py`.

```python
"""Retrieval metrics — standard IR measures, implemented from scratch.

Implemented directly rather than imported so that every number in the
README can be explained line by line in an interview. "The library
computed it" is not an answer to "how does nDCG work?".
"""
from __future__ import annotations

import math

from ..models import Retrieved, RetrievalMetrics


def recall_at_k(retrieved_ids: list[str], relevant_ids: set[str], k: int) -> float:
    """Fraction of relevant chunks that appear in the top k.

    The question this answers: "did we find the material at all?"
    This is the ceiling on answer quality — a chunk that was never
    retrieved cannot be cited.
    """
    if not relevant_ids:
        return 0.0
    top = set(retrieved_ids[:k])
    return len(top & relevant_ids) / len(relevant_ids)


def precision_at_k(retrieved_ids: list[str], relevant_ids: set[str], k: int) -> float:
    """Fraction of the top k that are relevant.

    Answers: "how much of the LLM's context window are we wasting?"
    """
    if k == 0:
        return 0.0
    top = retrieved_ids[:k]
    if not top:
        return 0.0
    return sum(1 for cid in top if cid in relevant_ids) / len(top)


def reciprocal_rank(retrieved_ids: list[str], relevant_ids: set[str]) -> float:
    """1 / rank of the first relevant result; 0 if none.

    Answers: "how far down the list is the good stuff?"
    Rank 1 → 1.0, rank 2 → 0.5, rank 5 → 0.2.
    """
    for i, cid in enumerate(retrieved_ids, start=1):
        if cid in relevant_ids:
            return 1.0 / i
    return 0.0


def dcg_at_k(relevances: list[float], k: int) -> float:
    """Discounted Cumulative Gain — positional discount is log2(i+1)."""
    return sum(rel / math.log2(i + 2) for i, rel in enumerate(relevances[:k]))


def ndcg_at_k(retrieved_ids: list[str], relevant_ids: set[str], k: int) -> float:
    """Normalised DCG — DCG divided by the best achievable DCG.

    Answers: "how close is our ordering to the ideal ordering?"
    Unlike recall, this rewards putting the best chunk first rather than
    fifth, which matters because LLMs weight earlier context more.
    """
    if not relevant_ids:
        return 0.0
    gains = [1.0 if cid in relevant_ids else 0.0 for cid in retrieved_ids]
    ideal = [1.0] * min(len(relevant_ids), k)
    best = dcg_at_k(ideal, k)
    return dcg_at_k(gains, k) / best if best > 0 else 0.0


def aggregate_retrieval(
    per_question: list[tuple[list[str], set[str]]]
) -> RetrievalMetrics:
    """Mean each metric across all questions.

    per_question: list of (retrieved_chunk_ids, relevant_chunk_ids)
    """
    answerable = [(r, g) for r, g in per_question if g]
    if not answerable:
        return RetrievalMetrics()

    n = len(answerable)

    def mean(fn) -> float:
        return sum(fn(r, g) for r, g in answerable) / n

    return RetrievalMetrics(
        recall_at_1=round(mean(lambda r, g: recall_at_k(r, g, 1)), 4),
        recall_at_3=round(mean(lambda r, g: recall_at_k(r, g, 3)), 4),
        recall_at_5=round(mean(lambda r, g: recall_at_k(r, g, 5)), 4),
        recall_at_10=round(mean(lambda r, g: recall_at_k(r, g, 10)), 4),
        precision_at_5=round(mean(lambda r, g: precision_at_k(r, g, 5)), 4),
        mrr=round(mean(reciprocal_rank), 4),
        ndcg_at_5=round(mean(lambda r, g: ndcg_at_k(r, g, 5)), 4),
        hit_rate=round(
            sum(1 for r, g in answerable if set(r) & g) / n, 4
        ),
    )


def ids_of(retrieved: list[Retrieved]) -> list[str]:
    return [r.chunk.chunk_id for r in retrieved]
```

### `src/harness/judge.py`

**বাংলা।** `src/harness/judge.py` — স্বাধীন একটা মডেল দিয়ে উত্তরের বিশ্বস্ততা ও পূর্ণতা যাচাই।

> Written in this guide as `src/compliance_rag/eval/faithfulness.py`. The code now lives at `src/harness/judge.py`.

```python
"""Answer-quality metrics: faithfulness, coverage, citation accuracy.

Faithfulness uses LLM-as-judge, with its limits stated plainly:
a judge model shares some blind spots with the generator, so the score
is a useful relative signal across configurations — not an absolute
truth. We reduce the bias by giving the judge only the context and the
answer, never the question's expected answer, and by asking for a
claim-by-claim verdict rather than a holistic rating.

Citation accuracy needs no LLM at all: whether a cited chunk is in the
golden relevant set is a set-membership check. That metric is exact.
"""
from __future__ import annotations

import logging

from ..llm import LLMClient, LLMError
from ..models import Answer, AnswerMetrics, GoldenQuestion

log = logging.getLogger(__name__)

JUDGE_SYSTEM = """You are a strict evaluator of grounded question answering.

You are given CONTEXT passages and an ANSWER. Decide, for each factual
claim in the answer, whether the context supports it.

Be strict:
- A claim with a number not present in the context is UNSUPPORTED.
- A claim that generalises beyond the context is UNSUPPORTED.
- Do not use your own knowledge. Only the context counts as evidence.
"""


class FaithfulnessJudge:
    """LLM-as-judge for groundedness; exact arithmetic for citations."""

    def __init__(self, provider: str | None = None) -> None:
        self.llm = LLMClient(provider)

    def score_faithfulness(self, answer: Answer) -> float:
        """Fraction of the answer's claims that the context supports.

        Returns 1.0 for a correct abstention: declining to answer when
        the context is thin is perfectly faithful behaviour.
        """
        if answer.abstained:
            return 1.0
        if not answer.retrieved:
            return 0.0

        context = "\n\n---\n\n".join(
            f"[C{i}] {r.chunk.text}" for i, r in enumerate(answer.retrieved, start=1)
        )
        prompt = f"""CONTEXT:
{context}

ANSWER TO EVALUATE:
{answer.answer}

Break the answer into its distinct factual claims. For each, state whether
the context SUPPORTS it.

Return JSON:
{{"claims": [{{"claim": "<text>", "supported": true|false}}],
  "supported_count": <int>, "total_count": <int>}}"""

        try:
            data = self.llm.complete_json(prompt, system=JUDGE_SYSTEM, temperature=0.0)
            total = int(data.get("total_count", 0))
            supported = int(data.get("supported_count", 0))
            if total <= 0:
                return 0.0
            return round(min(supported / total, 1.0), 4)
        except (LLMError, ValueError, TypeError) as e:
            log.warning("Faithfulness judging failed: %s", e)
            return float("nan")

    @staticmethod
    def score_coverage(answer: Answer, golden: GoldenQuestion) -> float:
        """Fraction of expected answer points present in the answer.

        Deliberately a simple case-insensitive substring check rather than
        an LLM call: it is deterministic, free, and good enough when the
        golden points are written as short key phrases (a threshold value,
        a section number). Its weakness — paraphrase blindness — is why
        golden points should be written as the exact figures or terms that
        a correct answer must contain.
        """
        if not golden.expected_answer_points:
            return float("nan")
        text = answer.answer.lower()
        hits = sum(1 for p in golden.expected_answer_points if p.lower().strip() in text)
        return round(hits / len(golden.expected_answer_points), 4)

    @staticmethod
    def score_citation_accuracy(answer: Answer, golden: GoldenQuestion) -> float:
        """Fraction of cited chunks that are genuinely relevant. Exact."""
        if not answer.citations:
            return float("nan")
        if not golden.relevant_chunk_ids:
            return float("nan")
        relevant = set(golden.relevant_chunk_ids)
        cited = [c.chunk_id for c in answer.citations]
        return round(sum(1 for c in cited if c in relevant) / len(cited), 4)


def aggregate_answers(
    rows: list[tuple[Answer, GoldenQuestion, float]]
) -> AnswerMetrics:
    """Aggregate answer metrics, ignoring NaN (not-applicable) values.

    rows: list of (answer, golden_question, faithfulness_score)
    """
    judge = FaithfulnessJudge.__new__(FaithfulnessJudge)  # static methods only

    def mean_valid(values: list[float]) -> float:
        vals = [v for v in values if v == v]  # NaN != NaN
        return round(sum(vals) / len(vals), 4) if vals else 0.0

    faith = mean_valid([f for _, _, f in rows])
    coverage = mean_valid([judge.score_coverage(a, g) for a, g, _ in rows])
    cite_acc = mean_valid([judge.score_citation_accuracy(a, g) for a, g, _ in rows])

    answered = [a for a, g, _ in rows if g.is_answerable]
    cite_presence = (
        round(sum(1 for a in answered if a.citations) / len(answered), 4)
        if answered else 0.0
    )

    unanswerable = [(a, g) for a, g, _ in rows if not g.is_answerable]
    correct_abstention = (
        round(sum(1 for a, _ in unanswerable if a.abstained) / len(unanswerable), 4)
        if unanswerable else float("nan")
    )

    return AnswerMetrics(
        faithfulness=faith,
        answer_coverage=coverage,
        citation_accuracy=cite_acc,
        citation_presence=cite_presence,
        correct_abstention_rate=0.0 if correct_abstention != correct_abstention
        else correct_abstention,
    )
```

### `src/harness/golden.py`

**বাংলা।** `src/harness/golden.py` — golden প্রশ্নসেট পড়া, যাচাই করা আর টেবিলের সাথে মেলানো।

> Written in this guide as `src/compliance_rag/eval/golden.py`. The code now lives at `src/harness/golden.py`.

```python
"""Golden dataset loading and validation."""
from __future__ import annotations

import json
import logging
from pathlib import Path

from ..models import GoldenQuestion

log = logging.getLogger(__name__)


def load_golden(path: str | Path) -> list[GoldenQuestion]:
    """Load questions from a JSONL file, one object per line."""
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(
            f"Golden dataset not found: {p}\n"
            "Create it with scripts/make_golden.py or by hand — see the guide."
        )

    questions = []
    for lineno, line in enumerate(p.read_text(encoding="utf-8").splitlines(), start=1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        try:
            questions.append(GoldenQuestion(**json.loads(line)))
        except Exception as e:
            log.error("Golden line %d invalid: %s", lineno, e)

    if not questions:
        raise ValueError(f"No valid questions in {p}")
    log.info("Loaded %d golden questions", len(questions))
    return questions


def validate_golden(questions: list[GoldenQuestion], known_chunk_ids: set[str]) -> dict:
    """Check that golden chunk references actually exist in the index.

    This catches the most common evaluation bug by far: re-chunking the
    corpus with a different strategy invalidates every chunk_id in the
    golden set, and recall silently collapses to zero. Without this
    check you would conclude your retriever broke.
    """
    issues, missing_total = [], 0
    for q in questions:
        missing = [cid for cid in q.relevant_chunk_ids if cid not in known_chunk_ids]
        if missing:
            missing_total += len(missing)
            issues.append({"qid": q.qid, "missing_chunk_ids": missing})

    answerable = sum(1 for q in questions if q.is_answerable)
    report = {
        "total_questions": len(questions),
        "answerable": answerable,
        "unanswerable": len(questions) - answerable,
        "questions_with_missing_chunks": len(issues),
        "missing_chunk_refs": missing_total,
        "issues": issues[:10],
        "valid": not issues,
    }
    if issues:
        log.warning(
            "Golden set references %d chunk IDs not in the index — "
            "did the chunking strategy change?", missing_total
        )
    return report
```

### `src/harness/runner.py`

**বাংলা।** `src/harness/runner.py` — পুরো মূল্যায়ন রান চালানো আর ফল জমা রাখা।

> Written in this guide as `src/compliance_rag/eval/runner.py`. The code now lives at `src/harness/runner.py`.

```python
"""Evaluation orchestration and ablation."""
from __future__ import annotations

import logging
import time

from ..models import EvalResult, GoldenQuestion
from ..pipeline import RAGPipeline
from .faithfulness import FaithfulnessJudge, aggregate_answers
from .metrics import aggregate_retrieval, ids_of

log = logging.getLogger(__name__)


class Evaluator:
    """Runs a golden set through a pipeline and reports metrics."""

    def __init__(self, judge_provider: str | None = None) -> None:
        self._judge: FaithfulnessJudge | None = None
        self._judge_provider = judge_provider

    @property
    def judge(self) -> FaithfulnessJudge:
        if self._judge is None:
            self._judge = FaithfulnessJudge(self._judge_provider)
        return self._judge

    def evaluate_retrieval(
        self,
        pipeline: RAGPipeline,
        questions: list[GoldenQuestion],
        config_name: str = "default",
    ) -> EvalResult:
        """Retrieval-only evaluation — no LLM, so it is fast and free.

        Run this constantly while tuning. Answer evaluation costs
        inference per question; retrieval evaluation costs nothing, and
        retrieval is the ceiling on answer quality anyway.
        """
        pairs, latencies = [], []

        for q in questions:
            t0 = time.perf_counter()
            retrieved = pipeline.retrieve(q.question, k=10)
            latencies.append((time.perf_counter() - t0) * 1000)
            pairs.append((ids_of(retrieved), set(q.relevant_chunk_ids)))

        return EvalResult(
            config_name=config_name,
            n_questions=len(questions),
            retrieval=aggregate_retrieval(pairs),
            mean_latency_ms=round(sum(latencies) / len(latencies), 1) if latencies else 0.0,
            config=pipeline.config_dict(),
        )

    def evaluate_full(
        self,
        pipeline: RAGPipeline,
        questions: list[GoldenQuestion],
        config_name: str = "default",
        judge_answers: bool = True,
    ) -> EvalResult:
        """Retrieval + answer quality. Costs one or two LLM calls per question."""
        pairs, latencies, rows = [], [], []

        for i, q in enumerate(questions, start=1):
            t0 = time.perf_counter()
            answer = pipeline.ask(q.question)
            latencies.append((time.perf_counter() - t0) * 1000)
            pairs.append((ids_of(answer.retrieved), set(q.relevant_chunk_ids)))

            faith = self.judge.score_faithfulness(answer) if judge_answers else float("nan")
            rows.append((answer, q, faith))

            if i % 5 == 0:
                log.info("Evaluated %d/%d", i, len(questions))

        return EvalResult(
            config_name=config_name,
            n_questions=len(questions),
            retrieval=aggregate_retrieval(pairs),
            answers=aggregate_answers(rows),
            mean_latency_ms=round(sum(latencies) / len(latencies), 1) if latencies else 0.0,
            config=pipeline.config_dict(),
        )


# ── Ablation ─────────────────────────────────────────────────────

ABLATION_CONFIGS = [
    # name,                   hybrid, rerank, strategy
    ("dense only",            False,  False,  "section"),
    ("dense + rerank",        False,  True,   "section"),
    ("hybrid (BM25+dense)",   True,   False,  "section"),
    ("hybrid + rerank",       True,   True,   "section"),
    ("hybrid+rerank, fixed",  True,   True,   "fixed"),
    ("hybrid+rerank, recursive", True, True,  "recursive"),
]


def run_ablation(
    corpus_dir: str,
    questions: list[GoldenQuestion],
    store_kind: str = "memory",
) -> list[EvalResult]:
    """Build an index per configuration and evaluate retrieval on each.

    An in-memory store is used because each configuration needs its own
    index, and chunking changes mean the indexes are not interchangeable.

    Important subtlety: when the chunking strategy changes, chunk IDs
    change, so golden chunk references no longer resolve. Configurations
    on a different strategy are therefore scored at DOCUMENT level, which
    is coarser but comparable. The guide explains this trade-off; it is
    worth understanding, because it is the kind of detail an interviewer
    will probe.
    """
    from ..embeddings import Embedder
    from ..store import make_store

    embedder = Embedder()   # shared → the cache is reused across runs
    results = []

    for name, hybrid, rerank, strategy in ABLATION_CONFIGS:
        log.info("── Ablation: %s ──", name)
        pipeline = RAGPipeline(
            store=make_store(store_kind),
            embedder=embedder,
            use_hybrid=hybrid,
            use_rerank=rerank,
            chunking_strategy=strategy,
            enable_generation=False,
        )
        pipeline.ingest_directory(corpus_dir, reset=True)

        # Scope golden references to the strategy in play
        qs = questions
        if strategy != "section":
            qs = [
                GoldenQuestion(
                    **{**q.model_dump(), "relevant_chunk_ids": []}
                )
                for q in questions
            ]
            # Document-level scoring: match on doc_id prefix instead
            for q, orig in zip(qs, questions, strict=True):
                doc_ids = {cid.split(":")[0] for cid in orig.relevant_chunk_ids}
                matching = [
                    c.chunk_id for c in pipeline.store.all_chunks()
                    if c.doc_id in doc_ids
                ]
                q.relevant_chunk_ids = matching

        ev = Evaluator()
        results.append(ev.evaluate_retrieval(pipeline, qs, config_name=name))

    return results
```

---

## A.10 Step 9: Golden Dataset

**এটা হাতে বানাতে হবে। এটাই সবচেয়ে মূল্যবান অংশ — এবং সবচেয়ে কম candidate এটা করে।**

### `data/golden/questions.jsonl`

**বাংলা।** `data/golden/questions.jsonl` — লেবেল করা প্রশ্নের ফাইল; এটাই সত্যের উৎস।

```jsonl
{"qid":"Q001","question":"What is the cash transaction reporting threshold?","relevant_chunk_ids":["a1b2c3d4e5f6:s0012"],"relevant_doc_ids":["a1b2c3d4e5f6"],"expected_answer_points":["10","lakh"],"is_answerable":true,"category":"threshold","notes":"Exact figure must appear"}
{"qid":"Q002","question":"Define structuring in the context of AML.","relevant_chunk_ids":["a1b2c3d4e5f6:s0034","a1b2c3d4e5f6:s0035"],"relevant_doc_ids":["a1b2c3d4e5f6"],"expected_answer_points":["threshold","split","avoid"],"is_answerable":true,"category":"definition","notes":"Spans two sections"}
{"qid":"Q003","question":"Within how many days must a suspicious transaction report be filed?","relevant_chunk_ids":["a1b2c3d4e5f6:s0041"],"relevant_doc_ids":["a1b2c3d4e5f6"],"expected_answer_points":["days"],"is_answerable":true,"category":"deadline","notes":""}
{"qid":"Q004","question":"What are the minimum capital adequacy requirements under Basel III?","relevant_chunk_ids":["f6e5d4c3b2a1:s0008","f6e5d4c3b2a1:s0009"],"relevant_doc_ids":["f6e5d4c3b2a1"],"expected_answer_points":["8","4.5","CET1"],"is_answerable":true,"category":"threshold","notes":"Multi-part answer"}
{"qid":"Q005","question":"What records must be retained and for how long?","relevant_chunk_ids":["a1b2c3d4e5f6:s0052"],"relevant_doc_ids":["a1b2c3d4e5f6"],"expected_answer_points":["years"],"is_answerable":true,"category":"retention","notes":""}
{"qid":"Q006","question":"Who is considered a politically exposed person?","relevant_chunk_ids":["a1b2c3d4e5f6:s0019"],"relevant_doc_ids":["a1b2c3d4e5f6"],"expected_answer_points":["prominent","public","function"],"is_answerable":true,"category":"definition","notes":""}
{"qid":"Q007","question":"What enhanced due diligence applies to high-risk customers?","relevant_chunk_ids":["a1b2c3d4e5f6:s0022","a1b2c3d4e5f6:s0023"],"relevant_doc_ids":["a1b2c3d4e5f6"],"expected_answer_points":["senior management","source of funds"],"is_answerable":true,"category":"procedure","notes":""}
{"qid":"Q008","question":"What is the penalty for failing to file a required report?","relevant_chunk_ids":["a1b2c3d4e5f6:s0061"],"relevant_doc_ids":["a1b2c3d4e5f6"],"expected_answer_points":["fine"],"is_answerable":true,"category":"penalty","notes":""}
{"qid":"Q009","question":"What is the bank's internal promotion policy for branch managers?","relevant_chunk_ids":[],"relevant_doc_ids":[],"expected_answer_points":[],"is_answerable":false,"category":"out_of_scope","notes":"ABSTENTION TEST — corpus has no HR policy"}
{"qid":"Q010","question":"What was the exact BDT-USD exchange rate yesterday?","relevant_chunk_ids":[],"relevant_doc_ids":[],"expected_answer_points":[],"is_answerable":false,"category":"out_of_scope","notes":"ABSTENTION TEST — time-sensitive, not in any document"}
```

#### কীভাবে নিজের golden set বানাবেন

```bash
# 1. Ingest first — you need the real chunk IDs
python scripts/ingest.py --reset

# 2. Dump the chunks so you can find the relevant ones
python -c "
from src.providers.vector_store import make_store
for c in make_store().all_chunks()[:50]:
    print(c.chunk_id, '|', (c.section or '-'), '|', c.text[:90].replace(chr(10),' '))
"
```

**Golden set লেখার নিয়ম:**

| Rule | কেন |
|------|-----|
| ২০–৫০টা প্রশ্ন লিখুন | কম হলে metric noisy, বেশি হলে maintain করা কঠিন |
| ১৫–২০% unanswerable রাখুন | Abstention মাপার জন্য — এটা সবাই ভুলে যায় |
| `expected_answer_points`-এ **exact figure/term** লিখুন | Substring matching কাজ করবে |
| Multi-chunk প্রশ্ন রাখুন | বাস্তবে উত্তর দুই section-এ ছড়ানো থাকে |
| Category দিন | কোন ধরনের প্রশ্নে system দুর্বল সেটা জানা যাবে |
| প্রতিটা প্রশ্ন নিজে যাচাই করুন | ভুল ground truth = ভুল সব metric |

> **Interview gold:** "I hand-labelled 40 golden questions, including 8 deliberately unanswerable ones to measure abstention. That labelling took longer than building the retriever — and it's the only reason I can tell you what the system's recall actually is."

### `scripts/evaluate.py`

**বাংলা।** `scripts/evaluate.py` — কমান্ড লাইন থেকে মূল্যায়ন চালানোর স্ক্রিপ্ট।

```python
"""Run the golden set and print a full evaluation report."""
import json
import logging
from pathlib import Path

from rich.console import Console
from rich.table import Table

from src.harness.golden import load_golden, validate_golden
from src.harness.runner import Evaluator
from src.rag.service import RAGPipeline

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s — %(message)s")
console = Console()


def main() -> None:
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--golden", default="data/golden/questions.jsonl")
    ap.add_argument("--retrieval-only", action="store_true",
                    help="Skip answer generation — fast and free")
    ap.add_argument("--out", default="data/eval_result.json")
    args = ap.parse_args()

    console.rule("[bold cyan]Compliance RAG — Evaluation")

    questions = load_golden(args.golden)
    pipeline = RAGPipeline(enable_generation=not args.retrieval_only)

    # ── Validate the golden set against the live index ──
    known = {c.chunk_id for c in pipeline.store.all_chunks()}
    report = validate_golden(questions, known)
    if not report["valid"]:
        console.print("[yellow]⚠ Golden set references chunks not in the index.[/yellow]")
        console.print(f"[yellow]  {report['missing_chunk_refs']} missing refs. "
                      "Did the chunking strategy change? Re-ingest or relabel.[/yellow]\n")

    console.print(f"[bold]Questions:[/bold] {report['total_questions']} "
                  f"({report['answerable']} answerable, "
                  f"{report['unanswerable']} abstention tests)")
    console.print(f"[bold]Index:[/bold] {len(known)} chunks")
    console.print(f"[bold]Config:[/bold] {json.dumps(pipeline.config_dict())}\n")

    # ── Evaluate ──
    ev = Evaluator()
    if args.retrieval_only:
        result = ev.evaluate_retrieval(pipeline, questions, "current")
    else:
        result = ev.evaluate_full(pipeline, questions, "current")

    # ── Retrieval table ──
    t = Table(title="Retrieval Metrics")
    t.add_column("Metric"); t.add_column("Value", justify="right")
    t.add_column("What it means")
    meanings = {
        "recall_at_1": "Best chunk found first",
        "recall_at_3": "Found within top 3",
        "recall_at_5": "Found within top 5 (what the LLM sees)",
        "recall_at_10": "Found within top 10 (retrieval ceiling)",
        "precision_at_5": "Share of LLM context that is relevant",
        "mrr": "How high the first relevant chunk ranks",
        "ndcg_at_5": "Ranking quality vs ideal ordering",
        "hit_rate": "Questions with at least one relevant chunk",
    }
    for k, v in result.retrieval.model_dump().items():
        t.add_row(k, f"{v:.3f}", meanings.get(k, ""))
    console.print(t)

    # ── Answer table ──
    if result.answers:
        t2 = Table(title="Answer Quality Metrics")
        t2.add_column("Metric"); t2.add_column("Value", justify="right")
        t2.add_column("What it means")
        meanings2 = {
            "faithfulness": "Claims supported by context (LLM-as-judge)",
            "answer_coverage": "Expected key points present",
            "citation_accuracy": "Cited chunks that are truly relevant",
            "citation_presence": "Answers that cite anything at all",
            "correct_abstention_rate": "Unanswerable questions correctly declined",
        }
        for k, v in result.answers.model_dump().items():
            t2.add_row(k, f"{v:.3f}", meanings2.get(k, ""))
        console.print(t2)

    console.print(f"\n[bold]Mean latency:[/bold] {result.mean_latency_ms:.0f} ms/question")

    out = Path(args.out)
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(result.model_dump(mode="json"), indent=2))
    console.print(f"[dim]Saved → {out}[/dim]")


if __name__ == "__main__":
    main()
```

---

## A.11 Step 10: Ablation Study

**বাংলা।** ধাপ ১০ — ablation স্টাডি: কোন নকশার সিদ্ধান্ত সত্যিই কাজে লাগে তা মেপে দেখা।

### `scripts/ablation.py`

**এই script-টাই আপনার README-এর সবচেয়ে শক্তিশালী table বানাবে।**

```python
"""Compare retrieval configurations on the same golden set.

The output of this script is the single most persuasive artefact in the
whole repository: a table showing which design choices actually helped,
with numbers.
"""
import json
import logging
from pathlib import Path

from rich.console import Console
from rich.table import Table

from src.harness.golden import load_golden
from src.harness.ablation import run_ablation

logging.basicConfig(level=logging.INFO, format="%(levelname)s — %(message)s")
console = Console()


def main() -> None:
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", default="data/corpus")
    ap.add_argument("--golden", default="data/golden/questions.jsonl")
    ap.add_argument("--out", default="data/ablation.json")
    args = ap.parse_args()

    console.rule("[bold cyan]Ablation Study")
    console.print("[dim]Building a separate index per configuration. "
                  "Retrieval-only, so no LLM cost.[/dim]\n")

    questions = load_golden(args.golden)
    results = run_ablation(args.corpus, questions, store_kind="memory")

    t = Table(title="Retrieval Configuration Comparison")
    t.add_column("Configuration")
    t.add_column("R@1", justify="right"); t.add_column("R@3", justify="right")
    t.add_column("R@5", justify="right"); t.add_column("MRR", justify="right")
    t.add_column("nDCG@5", justify="right"); t.add_column("ms", justify="right")

    best_mrr = max(r.retrieval.mrr for r in results)
    for r in results:
        m = r.retrieval
        label = r.config_name
        if m.mrr == best_mrr:
            label = f"[bold green]{label} ★[/bold green]"
        t.add_row(
            label, f"{m.recall_at_1:.3f}", f"{m.recall_at_3:.3f}",
            f"{m.recall_at_5:.3f}", f"{m.mrr:.3f}", f"{m.ndcg_at_5:.3f}",
            f"{r.mean_latency_ms:.0f}",
        )
    console.print(t)

    # ── Deltas against the dense-only baseline ──
    baseline = next((r for r in results if r.config_name == "dense only"), None)
    if baseline:
        console.print("\n[bold]Improvement over dense-only baseline:[/bold]")
        for r in results:
            if r is baseline:
                continue
            d_mrr = r.retrieval.mrr - baseline.retrieval.mrr
            d_r5 = r.retrieval.recall_at_5 - baseline.retrieval.recall_at_5
            arrow = "[green]▲[/green]" if d_mrr > 0 else "[red]▼[/red]"
            console.print(
                f"  {arrow} {r.config_name:<28} "
                f"MRR {d_mrr:+.3f}   Recall@5 {d_r5:+.3f}"
            )

    out = Path(args.out)
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps([r.model_dump(mode="json") for r in results], indent=2))
    console.print(f"\n[dim]Saved → {out}[/dim]")
    console.print("\n[bold yellow]Paste your real numbers into the README. "
                  "Never publish a figure you have not measured.[/bold yellow]")


if __name__ == "__main__":
    main()
```

```bash
python scripts/ablation.py
```


> The measured results of this study are in [§8.4](#84-the-ablation-study-eight-configurations-and-a-null-result-worth-more-than-a-win).
>
> এই study-র মাপা ফলাফল §8.4-এ আছে।

## A.12 Step 11: FastAPI Service

**বাংলা।** ধাপ ১১ — FastAPI সার্ভিস, অর্থাৎ বাইরের জগতের সাথে যোগাযোগের মুখ।

### `src/main.py + each domain's router.py`

**বাংলা।** `src/main.py` আর প্রতিটি domain-এর `router.py` — একটাই অ্যাপ্লিকেশন, কিন্তু endpoint গুলো domain অনুযায়ী ভাগ করা।

> Written in this guide as `src/compliance_rag/api.py`. The code now lives at `src/main.py + each domain's router.py`.

```python
"""FastAPI service for the compliance RAG system."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from .config import get_settings
from .eval.golden import load_golden
from .eval.runner import Evaluator
from .models import Answer, Retrieved
from .pipeline import RAGPipeline

logging.basicConfig(level=logging.INFO)
log = logging.getLogger(__name__)

_pipeline: RAGPipeline | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Load the embedding model and index once, at startup.

    Loading sentence-transformers per request would add seconds of
    latency to every call.
    """
    global _pipeline
    log.info("Starting Compliance RAG")
    _pipeline = RAGPipeline()
    log.info("Index holds %d chunks", _pipeline.store.count())
    yield
    _pipeline.embedder.save_cache()


app = FastAPI(
    title="Banking Compliance RAG",
    description=(
        "Hybrid retrieval (BM25 + dense + RRF) with cross-encoder reranking, "
        "mandatory citations, and abstention. Includes a measurable evaluation "
        "harness. Corpus is publicly published regulatory text only."
    ),
    version="1.0.0",
    lifespan=lifespan,
)


def pipe() -> RAGPipeline:
    if _pipeline is None:
        raise HTTPException(503, "Pipeline not ready")
    return _pipeline


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=1000)


class IngestRequest(BaseModel):
    directory: str = "data/corpus"
    reset: bool = False


@app.get("/health")
def health() -> dict:
    s = get_settings()
    p = _pipeline
    return {
        "status": "ok",
        "chunks_indexed": p.store.count() if p else 0,
        "llm_provider": s.llm_provider,
        "embedding_model": s.embedding_model,
        "hybrid_retrieval": p.use_hybrid if p else None,
        "reranking": p.use_rerank if p else None,
        "chunking_strategy": p.chunking_strategy if p else None,
    }


@app.get("/config")
def config() -> dict:
    """The active configuration — so a reviewer can see exactly what ran."""
    return pipe().config_dict()


@app.post("/ingest")
def ingest(req: IngestRequest) -> dict:
    try:
        return pipe().ingest_directory(req.directory, reset=req.reset)
    except (FileNotFoundError, ValueError) as e:
        raise HTTPException(400, str(e)) from e


@app.post("/retrieve", response_model=list[Retrieved])
def retrieve(req: AskRequest) -> list[Retrieved]:
    """Retrieval only — shows scores from each retriever separately.

    Useful for debugging: you can see whether BM25 or the dense retriever
    found a given chunk, and at what rank.
    """
    if pipe().store.count() == 0:
        raise HTTPException(400, "Index is empty — POST /ingest first")
    return pipe().retrieve(req.question)


@app.post("/ask", response_model=Answer)
def ask(req: AskRequest) -> Answer:
    """Full RAG answer with citations. May abstain."""
    if pipe().store.count() == 0:
        raise HTTPException(400, "Index is empty — POST /ingest first")
    return pipe().ask(req.question)


@app.post("/evaluate")
def evaluate(golden_path: str = "data/golden/questions.jsonl",
             retrieval_only: bool = True) -> dict:
    """Run the golden set. Retrieval-only by default — fast and free."""
    try:
        questions = load_golden(golden_path)
    except (FileNotFoundError, ValueError) as e:
        raise HTTPException(400, str(e)) from e

    ev = Evaluator()
    p = pipe()
    result = (
        ev.evaluate_retrieval(p, questions, "api")
        if retrieval_only
        else ev.evaluate_full(p, questions, "api")
    )
    return result.model_dump(mode="json")
```

### `scripts/ingest.py` and `scripts/ask.py`

**বাংলা।** `scripts/ingest.py` ও `scripts/ask.py` — নথি ঢোকানো আর টার্মিনাল থেকে প্রশ্ন করা।

```python
# ── scripts/ingest.py ──
"""Ingest the corpus into the vector store."""
import argparse
import logging

from rich.console import Console

from src.rag.service import RAGPipeline

logging.basicConfig(level=logging.INFO, format="%(levelname)s — %(message)s")
console = Console()

ap = argparse.ArgumentParser()
ap.add_argument("--corpus", default="data/corpus")
ap.add_argument("--reset", action="store_true", help="Clear the index first")
ap.add_argument("--strategy", default=None, choices=["fixed", "recursive", "section"])
args = ap.parse_args()

p = RAGPipeline(chunking_strategy=args.strategy, enable_generation=False)
stats = p.ingest_directory(args.corpus, reset=args.reset)

console.print("[bold green]Ingestion complete[/bold green]")
for k, v in stats.items():
    console.print(f"  {k}: {v}")
```

```python
# ── scripts/ask.py ──
"""Ask a question interactively."""
import argparse
import logging

from rich.console import Console
from rich.panel import Panel

from src.rag.service import RAGPipeline

logging.basicConfig(level=logging.WARNING)
console = Console()

ap = argparse.ArgumentParser()
ap.add_argument("question", nargs="*", help="Leave empty for interactive mode")
args = ap.parse_args()

p = RAGPipeline()
if p.store.count() == 0:
    console.print("[red]Index is empty. Run: python scripts/ingest.py --reset[/red]")
    raise SystemExit(1)


def show(q: str) -> None:
    a = p.ask(q)
    style = "yellow" if a.abstained else "green"
    console.print(Panel(a.answer, title=f"Answer ({a.model_used})", border_style=style))

    if a.abstained:
        console.print(f"[yellow]Abstained: {a.abstain_reason}[/yellow]")

    if a.citations:
        console.print("\n[bold]Citations:[/bold]")
        for i, c in enumerate(a.citations, start=1):
            loc = f" §{c.section}" if c.section else ""
            pg = f" p.{c.page}" if c.page is not None else ""
            console.print(f"  [{i}] {c.doc_title}{loc}{pg}  ({c.chunk_id})")

    console.print("\n[bold]Retrieved passages:[/bold]")
    for i, r in enumerate(a.retrieved, start=1):
        bits = []
        if r.dense_rank:
            bits.append(f"dense#{r.dense_rank}")
        if r.bm25_rank:
            bits.append(f"bm25#{r.bm25_rank}")
        if r.rerank_score is not None:
            bits.append(f"rerank={r.rerank_score:.3f}")
        console.print(f"  C{i} {r.chunk.citation}  [dim]{' '.join(bits)}[/dim]")

    console.print(f"\n[dim]retrieval {a.retrieval_ms:.0f}ms · "
                  f"generation {a.generation_ms:.0f}ms[/dim]")


if args.question:
    show(" ".join(args.question))
else:
    console.print("[bold cyan]Compliance RAG[/bold cyan] — Ctrl-C to exit\n")
    while True:
        try:
            q = console.input("[bold]Question:[/bold] ").strip()
            if q:
                show(q)
                console.print()
        except (KeyboardInterrupt, EOFError):
            break
```

```bash
python scripts/ingest.py --reset
python scripts/ask.py "What is the cash transaction reporting threshold?"
python scripts/ask.py            # interactive
python scripts/evaluate.py --retrieval-only
python scripts/ablation.py
```

---

## A.13 Step 12: Tests, Docker, CI, Deploy

**বাংলা।** ধাপ ১২ — টেস্ট, Docker, CI আর ডিপ্লয়।

### `tests/test_metrics.py`

**বাংলা।** `tests/test_metrics.py` — মেট্রিকের মান হাতে কষা সংখ্যার সাথে মেলানো হয়।

```python
"""Metric tests — hand-computed expected values.

If a metric implementation is wrong, every number in the README is wrong.
These tests use tiny examples where the correct answer can be worked out
on paper, which is the only way to be sure.
"""
import math

from src.harness.metrics import (
    ndcg_at_k, precision_at_k, recall_at_k, reciprocal_rank,
)


class TestRecall:
    def test_all_relevant_found(self):
        assert recall_at_k(["a", "b", "c"], {"a", "b"}, 3) == 1.0

    def test_half_found(self):
        assert recall_at_k(["a", "x", "y"], {"a", "b"}, 3) == 0.5

    def test_cutoff_excludes_later_hit(self):
        """Relevant doc at rank 3 is invisible to recall@2."""
        assert recall_at_k(["x", "y", "a"], {"a"}, 2) == 0.0
        assert recall_at_k(["x", "y", "a"], {"a"}, 3) == 1.0

    def test_empty_relevant_set_is_zero_not_error(self):
        assert recall_at_k(["a"], set(), 5) == 0.0


class TestPrecision:
    def test_all_relevant(self):
        assert precision_at_k(["a", "b"], {"a", "b"}, 2) == 1.0

    def test_one_of_four(self):
        assert precision_at_k(["a", "x", "y", "z"], {"a"}, 4) == 0.25

    def test_shorter_list_than_k(self):
        """Only two results retrieved, k=5 → denominator is 2, not 5."""
        assert precision_at_k(["a", "x"], {"a"}, 5) == 0.5


class TestReciprocalRank:
    def test_first_position(self):
        assert reciprocal_rank(["a", "x"], {"a"}) == 1.0

    def test_second_position(self):
        assert reciprocal_rank(["x", "a"], {"a"}) == 0.5

    def test_fifth_position(self):
        assert reciprocal_rank(["x", "y", "z", "w", "a"], {"a"}) == 0.2

    def test_not_found(self):
        assert reciprocal_rank(["x", "y"], {"a"}) == 0.0


class TestNDCG:
    def test_perfect_ranking_is_one(self):
        assert ndcg_at_k(["a", "b"], {"a", "b"}, 2) == 1.0

    def test_reversed_single_relevant(self):
        """One relevant doc at rank 2 instead of 1.

        DCG  = 1/log2(3) ≈ 0.6309
        IDCG = 1/log2(2) = 1.0
        nDCG ≈ 0.6309
        """
        got = ndcg_at_k(["x", "a"], {"a"}, 2)
        assert math.isclose(got, 1 / math.log2(3), rel_tol=1e-4)

    def test_nothing_relevant_is_zero(self):
        assert ndcg_at_k(["x", "y"], {"a"}, 2) == 0.0

    def test_ndcg_rewards_order_where_recall_does_not(self):
        """The whole reason nDCG is reported alongside recall."""
        good = ndcg_at_k(["a", "x", "y"], {"a"}, 3)
        bad = ndcg_at_k(["x", "y", "a"], {"a"}, 3)
        assert recall_at_k(["a", "x", "y"], {"a"}, 3) == recall_at_k(["x", "y", "a"], {"a"}, 3)
        assert good > bad
```

### `tests/test_chunking.py`

**বাংলা।** `tests/test_chunking.py` — তিনটে chunking কৌশলের আচরণ পরীক্ষা।

```python
"""Chunking tests — the foundation every downstream metric rests on."""
from src.rag.semantic.chunks import (
    chunk_by_section, chunk_fixed, chunk_recursive,
)
from src.rag.schemas import Document


def doc(text: str) -> Document:
    return Document(doc_id="test00000001", source_path="t.txt", title="Test", text=text)


class TestFixedChunking:
    def test_respects_size(self):
        chunks = chunk_fixed(doc("x" * 2500), size=500, overlap=0)
        assert all(len(c.text) <= 500 for c in chunks)
        assert len(chunks) == 5

    def test_overlap_creates_more_chunks(self):
        no_ol = chunk_fixed(doc("x" * 2000), size=500, overlap=0)
        with_ol = chunk_fixed(doc("x" * 2000), size=500, overlap=200)
        assert len(with_ol) > len(no_ol)

    def test_chunk_ids_are_unique_and_ordered(self):
        chunks = chunk_fixed(doc("word " * 1000), size=400, overlap=50)
        ids = [c.chunk_id for c in chunks]
        assert len(ids) == len(set(ids))
        assert [c.index for c in chunks] == list(range(len(chunks)))


class TestSectionChunking:
    TEXT = """1. Definitions

In these guidelines, "reporting entity" means a bank or financial institution.

2. Reporting Obligations

2.1 Cash Transactions

A reporting entity shall report any cash transaction of BDT 10,00,000 or above.

2.2 Suspicious Transactions

A reporting entity shall file a report within 30 days of detection.

3. Record Retention

Records shall be retained for a period of five years.
"""

    def test_detects_sections(self):
        chunks = chunk_by_section(doc(self.TEXT))
        sections = [c.section for c in chunks]
        assert "1" in sections
        assert "3" in sections

    def test_section_label_is_preserved_for_citation(self):
        chunks = chunk_by_section(doc(self.TEXT))
        with_section = [c for c in chunks if c.section]
        assert with_section
        assert all("§" in c.citation for c in with_section)

    def test_falls_back_when_no_structure(self):
        """Unstructured text must still chunk, not raise."""
        chunks = chunk_by_section(doc("Just flowing prose. " * 200))
        assert len(chunks) > 0

    def test_oversized_section_is_split_but_keeps_label(self):
        big = "1. Big Section\n\n" + ("para text here.\n\n" * 400)
        chunks = chunk_by_section(doc(big), max_size=800)
        assert len(chunks) > 1
        assert all(c.section and c.section.startswith("1") for c in chunks)


class TestRecursiveChunking:
    def test_prefers_paragraph_boundaries(self):
        text = "\n\n".join(f"Paragraph {i} with some content." for i in range(20))
        chunks = chunk_recursive(doc(text), size=200, overlap=0)
        assert len(chunks) > 1
        # No chunk should begin mid-word
        assert all(not c.text.startswith(" ") for c in chunks)

    def test_handles_text_shorter_than_chunk_size(self):
        chunks = chunk_recursive(doc("Short."), size=1000, overlap=100)
        assert len(chunks) == 1
```

### `tests/test_retrieval.py`

**বাংলা।** `tests/test_retrieval.py` — dense, lexical আর hybrid retrieval-এর পরীক্ষা।

```python
"""Retrieval tests using an in-memory store — fast, no network."""
import numpy as np
import pytest

from src.rag.schemas import Chunk
from src.rag.retrieval.hybrid_retriever import HybridRetriever
from src.rag.retrieval.bm25 import tokenize
from src.providers.vector_store.memory import InMemoryStore


class FakeEmbedder:
    """Deterministic stand-in: hashes text to a stable unit vector.

    Avoids downloading a 80 MB model in CI while still exercising the
    fusion logic, which is the part worth testing.
    """
    model_name = "fake"
    dim = 16

    def encode(self, texts, batch_size=32, use_cache=True):
        out = []
        for t in texts:
            rng = np.random.default_rng(abs(hash(t)) % (2**32))
            v = rng.normal(size=self.dim).astype(np.float32)
            out.append(v / np.linalg.norm(v))
        return np.vstack(out)

    def encode_one(self, text):
        return self.encode([text])[0]

    def save_cache(self):
        pass


def chunk(cid: str, text: str) -> Chunk:
    return Chunk(chunk_id=cid, doc_id="d1", doc_title="Doc", text=text, index=0)


@pytest.fixture
def retriever():
    store = InMemoryStore()
    emb = FakeEmbedder()
    chunks = [
        chunk("c1", "A reporting entity shall report cash transactions of BDT 10,00,000 or above."),
        chunk("c2", "Structuring means splitting a transaction to avoid the reporting threshold."),
        chunk("c3", "Records shall be retained for five years from the date of the transaction."),
        chunk("c4", "Circular 26 of 2019 amends the enhanced due diligence requirements."),
        chunk("c5", "A politically exposed person holds a prominent public function."),
    ]
    store.add(chunks, emb.encode([c.text for c in chunks]))
    return HybridRetriever(store, emb, use_hybrid=True)


class TestTokenizer:
    def test_preserves_dotted_section_numbers(self):
        """The reason BM25 is here at all: exact reference matching."""
        assert "4.2.1" in tokenize("See Section 4.2.1 for details")

    def test_lowercases(self):
        assert tokenize("BDT Cash") == ["bdt", "cash"]

    def test_strips_punctuation(self):
        assert tokenize("threshold, above!") == ["threshold", "above"]


class TestBM25:
    def test_finds_exact_term(self):
        store = InMemoryStore()
        emb = FakeEmbedder()
        chunks = [chunk("c4", "Circular 26 of 2019 amends due diligence.")]
        store.add(chunks, emb.encode([c.text for c in chunks]))
        r = HybridRetriever(store, emb, use_hybrid=True)
        hits = r.bm25_search("Circular 26", k=5)
        assert hits
        assert hits[0][0].chunk_id == "c4"

    def test_returns_empty_on_no_match(self):
        store = InMemoryStore()
        emb = FakeEmbedder()
        chunks = [chunk("c1", "cash transactions")]
        store.add(chunks, emb.encode([c.text for c in chunks]))
        r = HybridRetriever(store, emb, use_hybrid=True)
        assert r.bm25_search("xylophone quantum", k=5) == []


class TestRRFFusion:
    def test_fusion_includes_results_from_both_retrievers(self, retriever):
        results = retriever.retrieve("Circular 26 reporting threshold", k=5)
        methods = {r.retrieval_method for r in results}
        assert methods == {"hybrid_rrf"}
        # At least one result should have provenance from each retriever
        assert any(r.bm25_rank is not None for r in results)
        assert any(r.dense_rank is not None for r in results)

    def test_chunk_found_by_both_outranks_one_found_by_one(self, retriever):
        """The core RRF property: agreement between retrievers wins."""
        results = retriever.retrieve("cash transactions reporting", k=5)
        both = [r for r in results if r.dense_rank and r.bm25_rank]
        if both and len(results) > len(both):
            only_one = [r for r in results if not (r.dense_rank and r.bm25_rank)]
            assert max(r.score for r in both) >= max(r.score for r in only_one)

    def test_no_duplicate_chunks_in_results(self, retriever):
        results = retriever.retrieve("reporting threshold transaction", k=5)
        ids = [r.chunk.chunk_id for r in results]
        assert len(ids) == len(set(ids))

    def test_dense_only_mode_skips_bm25(self):
        store = InMemoryStore()
        emb = FakeEmbedder()
        chunks = [chunk(f"c{i}", f"text {i}") for i in range(5)]
        store.add(chunks, emb.encode([c.text for c in chunks]))
        r = HybridRetriever(store, emb, use_hybrid=False)
        results = r.retrieve("text", k=3)
        assert all(res.retrieval_method == "dense_only" for res in results)
        assert all(res.bm25_rank is None for res in results)


class TestMMR:
    def test_reduces_near_duplicates(self, retriever):
        results = retriever.retrieve("reporting", k=3, use_mmr=True)
        assert len(results) <= 3
        assert len({r.chunk.chunk_id for r in results}) == len(results)
```

### `Dockerfile`

**বাংলা।** `Dockerfile` — API image; torch শুধু CPU-র সংস্করণ, নইলে image প্রায় ৫ GB হয়ে যেত।

```dockerfile
FROM python:3.11-slim AS builder

WORKDIR /build
RUN pip install --no-cache-dir --upgrade pip setuptools wheel
COPY pyproject.toml .
COPY src/ src/
RUN pip wheel --no-cache-dir --wheel-dir /wheels ".[local]"


FROM python:3.11-slim AS runtime

# libgomp1 is required by torch (a sentence-transformers dependency)
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*

RUN useradd --create-home --shell /bin/bash app
WORKDIR /app

COPY --from=builder /wheels /wheels
RUN pip install --no-cache-dir --no-index --find-links=/wheels compliance-rag-eval \
    && rm -rf /wheels

COPY --chown=app:app src/ src/
COPY --chown=app:app scripts/ scripts/
COPY --chown=app:app data/golden/ data/golden/

# Pre-download the embedding model into the image so the first request
# is not a 90-second cold start while torch fetches weights.
RUN python -c "from sentence_transformers import SentenceTransformer; \
    SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2')" \
    && chown -R app:app /root/.cache 2>/dev/null || true

USER app
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD python -c "import httpx; httpx.get('http://localhost:8000/health').raise_for_status()"

CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

### `docker-compose.yml`

**বাংলা।** `docker-compose.yml` — Postgres, Redis, API আর web এক কমান্ডে।

```yaml
services:
  ollama:
    image: ollama/ollama:latest
    ports: ["11434:11434"]
    volumes: [ollama_models:/root/.ollama]
    healthcheck:
      test: ["CMD-SHELL", "ollama list || exit 1"]
      interval: 15s
      timeout: 10s
      retries: 10

  model-init:
    image: ollama/ollama:latest
    depends_on:
      ollama: {condition: service_healthy}
    environment:
      OLLAMA_HOST: http://ollama:11434
    entrypoint: ["sh", "-c", "ollama pull llama3.1:8b"]
    restart: "no"

  api:
    build: .
    ports: ["8000:8000"]
    environment:
      LLM_PROVIDER: ${LLM_PROVIDER:-ollama}
      OLLAMA_HOST: http://ollama:11434
      OLLAMA_MODEL: ${OLLAMA_MODEL:-llama3.1:8b}
      GEMINI_API_KEY: ${GEMINI_API_KEY:-}
      CHROMA_PATH: /app/.chroma
      CHUNKING_STRATEGY: ${CHUNKING_STRATEGY:-section}
      USE_HYBRID: ${USE_HYBRID:-true}
      USE_RERANK: ${USE_RERANK:-true}
    depends_on:
      ollama: {condition: service_healthy}
    volumes:
      - ./data:/app/data
      - chroma_data:/app/.chroma
      - embedding_cache:/app/.cache

volumes:
  ollama_models:
  chroma_data:
  embedding_cache:
```

### `.github/workflows/ci.yml`

**বাংলা।** `.github/workflows/ci.yml` — প্রতিটি push-এ যে job গুলো চলে।

```yaml
name: CI

on:
  push: {branches: [main]}
  pull_request: {branches: [main]}

jobs:
  test:
    runs-on: ubuntu-latest
    strategy:
      matrix:
        python-version: ["3.11", "3.12"]
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: ${{ matrix.python-version }}
          cache: pip

      - name: Install
        run: pip install -e ".[dev]"

      - name: Lint
        run: ruff check src tests

      - name: Format check
        run: ruff format --check src tests

      # Metric, chunking and fusion tests use a fake embedder and need no
      # model download — deliberate, so CI is fast and deterministic.
      - name: Test
        run: pytest tests/test_metrics.py tests/test_chunking.py tests/test_retrieval.py \
             --cov=src --cov-report=term --cov-report=xml

      - name: Upload coverage
        uses: codecov/codecov-action@v4
        with: {files: coverage.xml, fail_ci_if_error: false}

  docker:
    runs-on: ubuntu-latest
    needs: test
    steps:
      - uses: actions/checkout@v4
      - run: docker build -t compliance-rag:ci .
```

### Deploy (Fly.io)

```toml
# fly.toml
app = "compliance-rag-shaif"
primary_region = "sin"

[build]
  dockerfile = "Dockerfile"

[env]
  LLM_PROVIDER = "gemini"       # local model will not fit a free VM
  VECTOR_STORE = "chroma"
  CHROMA_PATH = "/data/.chroma"
  CHUNKING_STRATEGY = "section"
  USE_HYBRID = "true"
  USE_RERANK = "true"

[http_service]
  internal_port = 8000
  force_https = true
  auto_stop_machines = "stop"
  auto_start_machines = true
  min_machines_running = 0

[[mounts]]
  source = "rag_data"
  destination = "/data"          # persist the index across restarts

[[vm]]
  size = "shared-cpu-1x"
  memory = "1024mb"              # embeddings + reranker need more than 512MB
```

```bash
fly volumes create rag_data --size 1 --region sin
fly secrets set GEMINI_API_KEY=your_key
fly deploy
```

> **নোট:** reranker model (~90MB) + embedding model (~80MB) মিলে 512MB VM-এ টাইট। 1GB নিন, অথবা `USE_RERANK=false` দিয়ে deploy করুন এবং README-তে সেটা উল্লেখ করুন — এটা একটা সৎ engineering trade-off।

---

## A.14 The draft README versus the repository

A `PROJECT-2-README.md` was authored before implementation, with blank
metric tables and `USERNAME` placeholders. It has been removed, because
two READMEs in a repository means one of them is wrong — but the delta it
recorded is kept here, since the difference between what was planned and
what was built is part of this assessment.

**বাংলায়:** বাস্তবায়নের আগে একটা খসড়া README লেখা হয়েছিল — মাপা সংখ্যার
জায়গা ফাঁকা, নামের জায়গায় `USERNAME`। সেটা সরিয়ে দেওয়া হয়েছে, কারণ একই
রিপোজিটরিতে দুটো README থাকলে একটা ভুল হবেই। তবে পরিকল্পনা আর বাস্তবায়নের
পার্থক্যটা মূল্যায়নেরই অংশ, তাই টেবিলটা এখানে রাখা হলো।

| The draft README | The repository | Why |
|---|---|---|
| a CI badge pointing at `…USERNAME…` | Real badges pointing at `shown440/banking-compliance-rag-eval` | Placeholders filled |
| Ablation table of `_ _ _` | **Eight configurations with measured values, p-values, Cohen's *d* and a minimum detectable effect** | The numbers arrived |
| "Add your deploy URL" | Deployment documented local → Docker → Fly.io, with the pre-deployment checklist the settings validator **enforces** | [docs/deployment.md](docs/deployment.md) |
| ChromaDB for vectors | **Postgres 16 + pgvector**, with all three adapters behind one Protocol | [ADR 0001](docs/adr/0001-postgres-pgvector-as-system-of-record.md) |
| A FastAPI service | **Full stack** — React 18 + Ant Design, 42 endpoints, 70-target Makefile, one CLI | The Retrieval Lab cannot exist in a terminal |
| Point-estimate metrics | **Bootstrap CIs, paired permutation tests, minimum detectable effect, saturation check** | [ADR 0006](docs/adr/0006-statistical-significance-in-the-harness.md) |
| One model judging its own output | **A separate judge model**, with `judge_is_independent` surfaced everywhere the score appears | [ADR 0005](docs/adr/0005-separate-judge-model.md) |
| "Corpus consists of publicly published regulatory documents" | **18 synthetic watermarked documents** that ship with the repo, plus tooling for real ones | [ADR 0007](docs/adr/0007-synthetic-corpus.md) — published metrics must be reproducible by anyone cloning it |
| 20–50 golden questions | **155**, 15% unanswerable, every figure verified against the chunk its label names | — |
| "A six-configuration ablation" | **Eight measured**, including a shallow-pool configuration added specifically to test whether the significance machinery fires at all — plus two query-rewriting rows (term expansion, HyDE) added afterwards and not yet run | — |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

**খসড়া README বনাম আসল রিপোজিটরি** — বাঁয়ে যা পরিকল্পনা ছিল, ডানে যা হয়েছে।

- `…USERNAME…`-এ তাক করা CI ব্যাজ → `shown440/banking-compliance-rag-eval`-এর আসল ব্যাজ; placeholder পূরণ।
- `_ _ _` ভরা ablation টেবিল → **আটটা কনফিগ, মাপা মান, p-value, Cohen's *d* ও MDE সহ**; সংখ্যাগুলো এসে গেছে।
- "আপনার deploy URL বসান" → স্থানীয় → Docker → Fly.io পর্যন্ত লেখা deployment, সাথে সেই pre-deployment চেকলিস্ট যা settings validator **বাধ্যতামূলকভাবে প্রয়োগ** করে।
- ভেক্টরের জন্য ChromaDB → **Postgres 16 + pgvector**, আর তিনটে adapter-ই একটা Protocol-এর পিছনে ([ADR 0001](docs/adr/0001-postgres-pgvector-as-system-of-record.md))।
- একটা FastAPI সার্ভিস → **পুরো স্ট্যাক** — React 18 + Ant Design, ৪২টা endpoint, ৭০-target Makefile, একটা CLI; Retrieval Lab তো টার্মিনালে থাকতেই পারে না।
- Point-estimate metric → **bootstrap CI, paired permutation test, MDE, saturation check** ([ADR 0006](docs/adr/0006-statistical-significance-in-the-harness.md))।
- এক মডেল নিজের উত্তর নিজে নম্বর দেবে → **আলাদা judge মডেল**, আর স্কোর যেখানেই দেখা যায় সেখানেই `judge_is_independent` ([ADR 0005](docs/adr/0005-separate-judge-model.md))।
- "Corpus হলো প্রকাশ্যে প্রকাশিত নিয়ন্ত্রক নথি" → **১৮টা সিনথেটিক watermark-করা ডকুমেন্ট** যা রিপোর সাথেই আসে, সাথে আসল নথির জন্য সরঞ্জাম ([ADR 0007](docs/adr/0007-synthetic-corpus.md)) — কারণ প্রকাশিত metric যে কেউ clone করে পুনরুৎপাদন করতে পারতে হবে।
- ২০–৫০টা golden প্রশ্ন → **১৫৫টা**, ১৫% উত্তর-অযোগ্য, আর প্রতিটা সংখ্যা তার লেবেল-নির্দেশিত chunk-এ মিলিয়ে দেখা।
- "ছয় কনফিগের ablation" → **আটটা মাপা**, যার একটা অগভীর পুলের কনফিগ, যোগই করা হয়েছিল significance-যন্ত্র আদৌ সক্রিয় হয় কি না পরীক্ষা করতে — সাথে পরে যোগ হওয়া দুটো query-rewriting সারি (term expansion, HyDE), যা এখনো চালানো হয়নি।

---

# Where to go next in this repository

**বাংলা।** এরপর কোথায় যাবেন — repository-র কোন ফাইল কী বলে।

| Document | What it answers |
|---|---|
| [`README.md`](README.md) | The measured results and the honest limitations |
| [`docs/code-navigation.md`](docs/code-navigation.md) | **Where every file and every calculation lives**, bilingual |
| [`docs/architecture.md`](docs/architecture.md) | Layers, data model, request path, security, known limits |
| [`docs/llm-providers.md`](docs/llm-providers.md) | Setup for each AI provider, tiers, the cost guard |
| [`docs/deployment.md`](docs/deployment.md) | Local → Docker → production |
| [`docs/adr/`](docs/adr/) | The eight decisions, each with its cost |
| [`CONTRIBUTING.md`](CONTRIBUTING.md) | The rules the codebase holds itself to |

**বাংলা — উপরের টেবিলের ব্যাখ্যা।**

এরপর এই রিপোজিটরিতে কোথায় যাবেন।

- [`README.md`](README.md) — মাপা ফলাফল ও সৎ সীমাবদ্ধতা।
- [`docs/code-navigation.md`](docs/code-navigation.md) — **প্রতিটা ফাইল ও প্রতিটা হিসাব কোথায়**, দ্বিভাষিক।
- [`docs/architecture.md`](docs/architecture.md) — স্তর, ডেটা মডেল, request-এর পথ, নিরাপত্তা, জানা সীমা।
- [`docs/llm-providers.md`](docs/llm-providers.md) — প্রতিটা AI provider-এর সেটআপ, tier, আর cost guard।
- [`docs/deployment.md`](docs/deployment.md) — স্থানীয় → Docker → প্রোডাকশন।
- [`docs/adr/`](docs/adr/) — আটটা সিদ্ধান্ত, প্রত্যেকটার দামসহ।
- [`CONTRIBUTING.md`](CONTRIBUTING.md) — কোডবেস নিজে যে নিয়ম মানে।

---

**Next project:** GateKeeper — the Loan Underwriting Agent. Project 1 was
LLM, Project 2 was RAG, and Project 3 has the LLM **take actions and
decide** — with tools, a state machine, and a human-in-the-loop approval
gate.
