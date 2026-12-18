"""Interview-prep knowledge base: question banks per role family and per skill, plus learning links that were checked to be live."""

R = lambda title, url: (title, url)  # noqa: E731

# ---- role families ---------------------------------------------------------------------------------------------
ROLE_TO_FAMILY = {
    "Any software development": "software", "Software Engineer / SDE": "software", "Frontend Developer": "frontend",
    "Backend Developer": "backend", "Full Stack Developer": "fullstack", "Mobile Developer (Android/iOS)": "mobile",
    "DevOps / Cloud Engineer": "devops", "QA / Test Engineer (SDET)": "qa", "Data Engineer": "data_eng",
    "Machine Learning / AI Engineer": "ml", "Data Analyst": "data_analyst", "Product Analyst": "product_analyst",
    "Business Analyst": "business_analyst", "Product Manager (incl. APM)": "pm", "UI/UX / Product Designer": "design",
    "Solutions / Support Engineer": "solutions", "Site Reliability Engineer (SRE)": "sre", "Member of Technical Staff (MTS)": "software",
    "Security Engineer": "security", "Embedded / Firmware Engineer": "embedded", "Technical Program / Project Manager": "tpm",
}

DEV_FAMILIES = {"software", "frontend", "backend", "fullstack", "mobile", "devops", "data_eng", "ml", "sre", "security", "embedded"}

_DSA = [R("NeetCode roadmap (structured DSA path)", "https://neetcode.io/roadmap"), R("LeetCode problem set", "https://leetcode.com/problemset/"),
        R("Striver's SDE sheet (popular in India)", "https://takeuforward.org/interviews/strivers-sde-sheet-top-coding-interview-problems/"),
        R("HackerRank interview preparation kit", "https://www.hackerrank.com/interview/interview-preparation-kit")]
_FUNDAMENTALS = [R("CS50 (CS fundamentals)", "https://cs50.harvard.edu/x/"), R("GeeksforGeeks interview preparation", "https://www.geeksforgeeks.org/interview-preparation/"),
                 R("roadmap.sh: computer science", "https://roadmap.sh/computer-science")]
_SYSTEM_DESIGN = [R("System Design Primer", "https://github.com/donnemartin/system-design-primer"), R("ByteByteGo", "https://bytebytego.com/"),
                  R("GeeksforGeeks system design tutorial", "https://www.geeksforgeeks.org/system-design-tutorial/"), R("roadmap.sh: system design", "https://roadmap.sh/system-design")]

FAMILIES = {
    "software": {
        "label": "Software engineer",
        "core": ["Data structures & algorithms", "OOP and design basics", "SQL and databases", "How the web works (HTTP, DNS, browsers)", "Your projects: be able to explain every decision"],
        "process": [
            "Recruiter or HR screen (15-30 min): background, expectations, notice period.",
            "Online assessment or phone screen: 1-2 coding problems (HackerRank, CodeSignal or LeetCode style).",
            "2-3 technical rounds: data structures and problem solving; mid level and above add low-level and system design.",
            "Hiring manager or behavioural round: projects, ownership, teamwork.",
            "HR round and offer discussion.",
        ],
        "technical": [
            "Explain time and space complexity of common operations on arrays, hash maps, trees and heaps.",
            "Reverse a linked list, then detect a cycle in one. Explain your approach before coding.",
            "Two-sum, longest substring without repeating characters, merge intervals: walk from brute force to optimal.",
            "What happens when you type a URL in the browser and press Enter?",
            "Explain the OOP principles with a real example; what are the SOLID principles?",
            "Process vs thread; what is a deadlock and how do you avoid it?",
            "SQL: find the second-highest salary; explain joins and when an index helps.",
            "Design a URL shortener (expected from mid level up): data model, scaling, trade-offs.",
        ],
        "role": [
            "Walk me through the most challenging project on your resume and your exact contribution.",
            "How do you debug a production issue you cannot reproduce locally?",
            "How do you decide what to test and how do you test the code you ship?",
        ],
        "practice": [
            "Solve 2-3 easy or medium problems a day on arrays, strings, hash maps, two pointers and sliding window.",
            "Do a timed 45-minute mock round and talk through your thinking out loud.",
            "Re-implement one feature of a project from scratch without looking at the code.",
        ],
        "resources": _DSA + _FUNDAMENTALS + _SYSTEM_DESIGN,
    },
    "frontend": {
        "label": "Frontend developer",
        "core": ["JavaScript fundamentals (closures, event loop, async)", "HTML and CSS layout", "A framework in depth (React, Angular or Vue)", "Browser rendering and web performance", "Accessibility and testing"],
        "process": [
            "Recruiter screen: background and stack.",
            "Machine-coding or take-home round: build a small UI (autocomplete, todo, modal) in 60-90 minutes.",
            "JavaScript and framework deep-dive round, often with small algorithm problems.",
            "Frontend system design (mid level and above): component architecture, state, performance.",
            "Hiring manager and HR rounds.",
        ],
        "technical": [
            "Explain the event loop, call stack and microtask queue in JavaScript.",
            "What are closures? Give a practical use.",
            "var vs let vs const; hoisting and the temporal dead zone.",
            "How does the browser render a page (DOM, CSSOM, layout, paint)? How do you make it faster?",
            "CSS: box model, flexbox vs grid, specificity, and how you would centre a div.",
            "React: how does reconciliation work and when do components re-render? How do you prevent needless renders?",
            "useEffect dependencies and common pitfalls (stale closures, infinite loops).",
            "Debounce vs throttle. Implement debounce.",
            "How do you manage state and data fetching in a large app?",
            "How would you make a custom dropdown accessible?",
        ],
        "role": [
            "Build a small component live and explain the trade-offs you made.",
            "How do you test frontend code (unit, integration, end-to-end)?",
            "How would you improve Core Web Vitals on a slow page?",
        ],
        "practice": [
            "Build an autocomplete, an infinite-scroll list and a modal from scratch in under an hour each.",
            "Implement debounce, throttle, Promise.all and a deep clone from memory.",
            "Run Lighthouse on a site you built and fix the top three issues.",
        ],
        "resources": [R("MDN: learn web development", "https://developer.mozilla.org/en-US/docs/Learn_web_development"), R("javascript.info", "https://javascript.info/"),
                      R("web.dev learn (performance, accessibility)", "https://web.dev/learn"),
                      R("Front-end developer interview questions", "https://github.com/h5bp/Front-end-Developer-Interview-Questions"),
                      R("roadmap.sh: frontend", "https://roadmap.sh/frontend")] + _DSA[:2],
    },
    "backend": {
        "label": "Backend developer",
        "core": ["Data structures & algorithms", "API design (REST)", "Databases: SQL, indexing, transactions", "Caching and concurrency", "System design basics"],
        "process": [
            "Recruiter screen.",
            "Coding round: 1-2 data structure problems.",
            "Backend deep-dive: API design, databases, concurrency, your language.",
            "System design round (mid level and above): scale a service, data model, caching, queues.",
            "Hiring manager and HR rounds.",
        ],
        "technical": [
            "Design a REST API for a resource: URLs, verbs, status codes, pagination, idempotency.",
            "SQL vs NoSQL: when would you choose each?",
            "Explain indexes, how they speed up reads and what they cost on writes.",
            "ACID properties and transaction isolation levels.",
            "Authentication vs authorization: sessions vs JWT, OAuth 2.",
            "Where would you add a cache and how do you invalidate it?",
            "What is the N+1 query problem and how do you avoid it?",
            "How does your language handle concurrency (threads, async/await, goroutines)?",
            "Design a rate limiter.",
            "How do you design for failure: timeouts, retries, idempotency, circuit breakers?",
        ],
        "role": [
            "Walk through designing and deploying a small service end to end.",
            "How do you monitor a service in production (logs, metrics, traces)?",
            "How do you change a database schema without downtime?",
        ],
        "practice": [
            "Build a small CRUD API with auth, pagination and tests, and deploy it.",
            "Write SQL for joins, group by, window functions and read an EXPLAIN plan.",
            "Practise two system design problems a week (URL shortener, chat, feed).",
        ],
        "resources": [R("roadmap.sh: backend", "https://roadmap.sh/backend"), R("roadmap.sh: API design", "https://roadmap.sh/api-design"),
                      R("REST API tutorial", "https://restfulapi.net/"), R("SQLBolt interactive SQL", "https://sqlbolt.com/"),
                      R("The Twelve-Factor App", "https://12factor.net/"), R("OWASP Top Ten", "https://owasp.org/www-project-top-ten/")] + _SYSTEM_DESIGN[:2] + _DSA[:2],
    },
    "fullstack": {
        "label": "Full stack developer",
        "core": ["JavaScript/TypeScript and a UI framework", "API design and a server language", "SQL and databases", "Data structures & algorithms", "Deploying and debugging a whole app"],
        "process": [
            "Recruiter screen.",
            "Coding or machine-coding round (UI or API).",
            "Frontend and backend deep-dive rounds.",
            "System design (mid level and above).",
            "Hiring manager and HR rounds.",
        ],
        "technical": [
            "Explain the event loop and async/await, in the browser and on the server.",
            "How does a request travel from the browser to your database and back?",
            "Design a REST API and the React (or other) UI that consumes it, including error and loading states.",
            "How do you handle authentication across frontend and backend?",
            "SQL vs NoSQL for this feature, and how would you model the data?",
            "Explain indexes and the N+1 query problem.",
            "How do you manage state and caching on the client?",
            "How would you deploy this app and monitor it?",
        ],
        "role": [
            "Walk me through a full-stack project: architecture, decisions and what you would change.",
            "How do you keep frontend and backend contracts in sync (OpenAPI, types)?",
            "Where do you put business logic and why?",
        ],
        "practice": [
            "Build a small full-stack app (auth, CRUD, deploy) and write down every design decision.",
            "Practise explaining your architecture on a whiteboard in 5 minutes.",
            "Solve 2 coding problems a day.",
        ],
        "resources": [R("roadmap.sh: full stack", "https://roadmap.sh/full-stack"), R("MDN: learn web development", "https://developer.mozilla.org/en-US/docs/Learn_web_development"),
                      R("javascript.info", "https://javascript.info/"), R("REST API tutorial", "https://restfulapi.net/"),
                      R("SQLBolt interactive SQL", "https://sqlbolt.com/")] + _DSA[:2] + _SYSTEM_DESIGN[:1],
    },
    "mobile": {
        "label": "Mobile developer",
        "core": ["Platform fundamentals (Android or iOS lifecycle)", "UI toolkit (Compose/SwiftUI/Flutter/React Native)", "Networking, storage and offline support", "Architecture (MVVM) and testing", "Data structures & algorithms"],
        "process": [
            "Recruiter screen.",
            "Coding round: data structures or a small app task.",
            "Platform deep-dive: lifecycle, threading, UI, architecture.",
            "App design (mid level and above): offline-first feed, image loading, sync.",
            "Hiring manager and HR rounds.",
        ],
        "technical": [
            "Explain the activity/fragment (or view controller) lifecycle and how state survives configuration changes.",
            "How do you keep the main thread free? What causes ANRs or jank?",
            "State management: ViewModel and Flow, or SwiftUI state and Combine.",
            "How do you build offline support and sync with a server?",
            "Implement pagination and image caching in a list. What are the pitfalls?",
            "How do you store secrets and tokens securely on the device?",
            "What is dependency injection and why use it?",
            "How do you test a mobile app and automate UI tests?",
        ],
        "role": [
            "Walk me through the architecture of an app you shipped.",
            "How do you reduce app size and startup time?",
            "How do you handle app versions and API changes?",
        ],
        "practice": [
            "Build a list-detail app with pagination, caching and offline mode.",
            "Profile an app for memory leaks and slow frames, and fix one.",
            "Solve 2 coding problems a day.",
        ],
        "resources": [R("Android developer courses", "https://developer.android.com/courses"), R("SwiftUI tutorials", "https://developer.apple.com/tutorials/swiftui"),
                      R("Flutter documentation", "https://docs.flutter.dev/"), R("React Native docs", "https://reactnative.dev/docs/getting-started"),
                      R("Kotlin docs", "https://kotlinlang.org/docs/getting-started.html")] + _DSA[:2],
    },
    "devops": {
        "label": "DevOps / cloud engineer",
        "core": ["Linux and networking", "CI/CD pipelines", "Containers and Kubernetes", "Infrastructure as code", "Monitoring and incident response"],
        "process": [
            "Recruiter screen.",
            "Technical screen: Linux, networking, scripting.",
            "Deep-dive: containers, Kubernetes, cloud services, infrastructure as code.",
            "Scenario round: troubleshooting an outage, designing a pipeline or architecture.",
            "Hiring manager and HR rounds.",
        ],
        "technical": [
            "Explain CI/CD and design a pipeline for a web service, including rollback.",
            "Docker image vs container; how do you keep images small and secure?",
            "Kubernetes: pods, deployments, services, ingress. How does a rolling update work?",
            "Terraform: state, modules, drift, remote backends.",
            "SLIs, SLOs and error budgets; how do you set up alerting?",
            "A service is slow in production. Walk through how you would troubleshoot.",
            "Linux: how do you find what is using CPU, memory or disk? Explain permissions and signals.",
            "Networking: DNS, TCP handshake, load balancers, TLS.",
            "How do you manage secrets safely?",
        ],
        "role": [
            "Describe an incident you handled and what you changed afterwards.",
            "How would you migrate a service to Kubernetes with no downtime?",
            "How do you control cloud cost?",
        ],
        "practice": [
            "Containerise a small app, write a CI pipeline for it and deploy it to a cluster.",
            "Write a Terraform module for a VPC and an instance, then destroy it.",
            "Break something on purpose and practise diagnosing it with logs and metrics.",
        ],
        "resources": [R("roadmap.sh: DevOps", "https://roadmap.sh/devops"), R("Docker get started", "https://docs.docker.com/get-started/"),
                      R("Kubernetes tutorials", "https://kubernetes.io/docs/tutorials/"), R("Terraform tutorials", "https://developer.hashicorp.com/terraform/tutorials"),
                      R("Google SRE books", "https://sre.google/books/"), R("Linux Journey", "https://www.linuxjourney.com/"),
                      R("GitHub Actions docs", "https://docs.github.com/en/actions"), R("AWS getting started", "https://aws.amazon.com/getting-started/")],
    },
    "qa": {
        "label": "QA / test engineer",
        "core": ["Testing fundamentals and test design", "Test automation (Selenium, Playwright, Cypress)", "API testing", "Writing bug reports", "CI and test reliability"],
        "process": [
            "Recruiter screen.",
            "Testing fundamentals round: test design, scenarios, bug reporting.",
            "Automation round: write a test or a small framework, or code a simple problem.",
            "API testing and tools (Postman, REST), SQL basics.",
            "Hiring manager and HR rounds.",
        ],
        "technical": [
            "Verification vs validation; test plan vs test strategy vs test case.",
            "How do you decide what to automate and what to test manually?",
            "Explain the test pyramid. Where do unit, API and UI tests fit?",
            "Write test cases for a login page: positive, negative, boundary, security, accessibility.",
            "How do you test an API beyond checking the status code?",
            "Selenium or Playwright: how do you handle dynamic waits and flaky tests?",
            "What makes a good bug report? Severity vs priority with examples.",
            "Regression, smoke, sanity and exploratory testing: explain each.",
            "How would you test a feature with no requirements document?",
            "How do you run automated tests in a CI pipeline and keep them fast and reliable?",
        ],
        "role": [
            "Describe the most important bug you found and how you found it.",
            "How would you test an elevator, a payment flow or a search box?",
            "Write a simple program to reverse a string or find duplicates, in your automation language.",
        ],
        "practice": [
            "Automate a login and checkout flow with Playwright or Selenium using the page-object pattern.",
            "Write API tests in Postman, then re-create them in code.",
            "Take any public website and write 20 test cases, then 5 bug reports.",
        ],
        "resources": [R("roadmap.sh: QA", "https://roadmap.sh/qa"), R("ISTQB", "https://www.istqb.org/"), R("Ministry of Testing", "https://www.ministryoftesting.com/"),
                      R("Selenium documentation", "https://www.selenium.dev/documentation/"), R("Playwright docs", "https://playwright.dev/docs/intro"),
                      R("Cypress docs", "https://docs.cypress.io/"), R("Postman learning center", "https://learning.postman.com/"), R("SQLBolt interactive SQL", "https://sqlbolt.com/")],
    },
    "data_eng": {
        "label": "Data engineer",
        "core": ["SQL (including window functions)", "Data modelling (star schema)", "ETL/ELT pipelines and orchestration", "Spark and distributed processing", "Data quality and streaming basics"],
        "process": [
            "Recruiter screen.",
            "SQL and Python screen.",
            "Pipeline and data modelling round.",
            "System design: batch or streaming architecture.",
            "Hiring manager and HR rounds.",
        ],
        "technical": [
            "ETL vs ELT and when you would choose each.",
            "Design a batch pipeline from an API to a warehouse. How do you make it idempotent and handle late data?",
            "Star vs snowflake schema; fact vs dimension tables.",
            "Partitioning, clustering and indexing: how do they change query cost?",
            "Spark: narrow vs wide transformations; what causes a shuffle?",
            "How do you ensure data quality (tests, contracts, monitoring)?",
            "Batch vs streaming; what does Kafka give you?",
            "SQL window functions: rank customers by monthly spend.",
            "How does Airflow schedule and retry tasks?",
        ],
        "role": [
            "Describe a pipeline you built and how you monitored it.",
            "A downstream dashboard shows wrong numbers. How do you trace the problem?",
            "How do you handle schema changes from a source system?",
        ],
        "practice": [
            "Build a small pipeline: API to Postgres or DuckDB, scheduled with Airflow, with tests.",
            "Practise 15 SQL window function and join problems.",
            "Model a sales or events dataset as a star schema.",
        ],
        "resources": [R("roadmap.sh: data engineer", "https://roadmap.sh/data-engineer"), R("Airflow docs", "https://airflow.apache.org/docs/"), R("Spark docs", "https://spark.apache.org/docs/latest/"),
                      R("Kafka introduction", "https://kafka.apache.org/intro"), R("SQLBolt interactive SQL", "https://sqlbolt.com/"), R("Mode SQL tutorial", "https://mode.com/sql-tutorial/"),
                      R("Kaggle Learn", "https://www.kaggle.com/learn")],
    },
    "ml": {
        "label": "Machine learning / AI engineer",
        "core": ["ML fundamentals and evaluation metrics", "Python, pandas and a framework (scikit-learn, PyTorch)", "Statistics and probability", "End-to-end ML projects and deployment", "Coding and SQL"],
        "process": [
            "Recruiter screen.",
            "Coding and SQL screen.",
            "ML fundamentals and project deep-dive.",
            "ML system design: data, features, model, serving, monitoring.",
            "Hiring manager and HR rounds.",
        ],
        "technical": [
            "Bias-variance trade-off; how do you detect over and underfitting?",
            "Precision, recall and F1: when is accuracy misleading?",
            "Regularisation (L1/L2), cross-validation, and data leakage.",
            "How do you handle imbalanced classes?",
            "Explain gradient descent and why the learning rate matters.",
            "Walk through an ML project end to end: framing, data, features, model, evaluation, deployment, monitoring.",
            "How does attention work in a transformer, at a high level?",
            "How do you evaluate an LLM-based feature?",
            "How do you deploy and monitor a model (drift, latency, rollbacks)?",
        ],
        "role": [
            "Describe a model you trained that did not work and what you learned.",
            "How would you build a recommendation or search ranking feature?",
            "How do you explain model results to non-technical stakeholders?",
        ],
        "practice": [
            "Complete two Kaggle-style projects end to end and write up the decisions.",
            "Implement logistic regression and k-means from scratch with NumPy.",
            "Serve a model behind an API and log its predictions.",
        ],
        "resources": [R("Google machine learning crash course", "https://developers.google.com/machine-learning/crash-course"), R("scikit-learn user guide", "https://scikit-learn.org/stable/user_guide.html"),
                      R("PyTorch tutorials", "https://pytorch.org/tutorials/"), R("Kaggle Learn", "https://www.kaggle.com/learn"), R("roadmap.sh: AI and data scientist", "https://roadmap.sh/ai-data-scientist"),
                      R("Khan Academy: statistics and probability", "https://www.khanacademy.org/math/statistics-probability"), R("pandas getting started", "https://pandas.pydata.org/docs/getting_started/")],
    },
    "data_analyst": {
        "label": "Data analyst",
        "core": ["SQL (joins, aggregation, window functions)", "Excel / spreadsheets", "A BI tool (Tableau or Power BI)", "Statistics basics", "Explaining insights to non-technical people"],
        "process": [
            "Recruiter screen.",
            "SQL test or live SQL round.",
            "Case study: analyse a dataset or investigate a metric drop.",
            "Tools round: Excel, BI dashboards, maybe Python.",
            "Hiring manager (stakeholder communication) and HR rounds.",
        ],
        "technical": [
            "SQL: top N per group, running totals, year-over-year growth (window functions).",
            "Explain joins and how you would spot duplicates or missing data after one.",
            "How do you clean a messy dataset? Walk through your steps.",
            "Mean vs median; when does each mislead? How do you treat outliers?",
            "What is a p-value and a confidence interval, in plain language?",
            "A KPI dropped 15% last week. How do you investigate?",
            "How do you choose a chart type? Critique a bad dashboard.",
            "Excel: XLOOKUP, pivot tables; when do you move to SQL or Python?",
            "How do you present findings to a non-technical stakeholder?",
        ],
        "role": [
            "Describe an analysis that changed a decision.",
            "How do you make sure your numbers are right before sharing them?",
            "How do you prioritise requests from several stakeholders?",
        ],
        "practice": [
            "Do 20 SQL problems on window functions, joins and CTEs.",
            "Build one dashboard from a public dataset and write a one-page summary of insights.",
            "Practise one metric-drop investigation out loud using a structure (data check, segments, causes).",
        ],
        "resources": [R("roadmap.sh: data analyst", "https://roadmap.sh/data-analyst"), R("SQLBolt interactive SQL", "https://sqlbolt.com/"), R("Mode SQL tutorial", "https://mode.com/sql-tutorial/"),
                      R("DataLemur SQL practice", "https://datalemur.com/"), R("StrataScratch", "https://www.stratascratch.com/"), R("Kaggle Learn", "https://www.kaggle.com/learn"),
                      R("Exceljet", "https://www.exceljet.net/"), R("Khan Academy: statistics and probability", "https://www.khanacademy.org/math/statistics-probability")],
    },
    "product_analyst": {
        "label": "Product analyst",
        "core": ["SQL for product metrics", "Metrics and experimentation (A/B tests)", "Funnels, retention and cohorts", "Product sense", "Communicating insights"],
        "process": [
            "Recruiter screen.",
            "SQL round: product-style queries (retention, funnels).",
            "Product case: define metrics for a feature or diagnose a drop.",
            "Experimentation and statistics round.",
            "Hiring manager (product partners) and HR rounds.",
        ],
        "technical": [
            "Define a north-star metric and input metrics for this company's product.",
            "How would you measure the success of a new feature? Name primary, guardrail and counter metrics.",
            "Design an A/B test: hypothesis, sample size, duration, pitfalls (peeking, novelty effect, sample ratio mismatch).",
            "Retention curves and cohort analysis: how do you read them and what actions follow?",
            "Conversion dropped on one funnel step. How do you diagnose it?",
            "SQL: compute DAU, WAU, MAU, 7-day retention and funnel conversion.",
            "Explain correlation vs causation using a product example.",
            "How do you prioritise analysis requests from multiple product managers?",
        ],
        "role": [
            "Tell me about an analysis that influenced a product decision.",
            "How would you evaluate a feature that cannot be A/B tested?",
            "Which metric would you track for a marketplace's health, and why?",
        ],
        "practice": [
            "Pick three well-known apps and write their north-star and input metrics.",
            "Do 15 retention and funnel SQL problems.",
            "Design one A/B test on paper including sample-size calculation.",
        ],
        "resources": [R("Mixpanel blog", "https://mixpanel.com/blog/"), R("Amplitude Academy", "https://amplitude.com/academy"), R("Lenny's Newsletter", "https://www.lennysnewsletter.com/"),
                      R("Mode SQL tutorial", "https://mode.com/sql-tutorial/"), R("DataLemur SQL practice", "https://datalemur.com/"), R("StrataScratch", "https://www.stratascratch.com/"),
                      R("roadmap.sh: data analyst", "https://roadmap.sh/data-analyst"), R("Khan Academy: statistics and probability", "https://www.khanacademy.org/math/statistics-probability")],
    },
    "business_analyst": {
        "label": "Business analyst",
        "core": ["Requirements gathering and documentation", "User stories and acceptance criteria", "Process mapping", "SQL and Excel for data validation", "Agile/Scrum and stakeholder management"],
        "process": [
            "Recruiter screen.",
            "BA fundamentals: SDLC, requirements, documentation.",
            "Case study: elicit requirements and write user stories for a scenario.",
            "Data and tools: SQL, Excel, Jira, process-mapping tools.",
            "Stakeholder and hiring manager rounds, then HR.",
        ],
        "technical": [
            "What does a BA do across the SDLC? How is it different from a product owner or project manager?",
            "How do you elicit requirements from stakeholders who disagree or do not know what they want?",
            "Write user stories with acceptance criteria for a password-reset feature.",
            "Functional vs non-functional requirements: give examples.",
            "How do you prioritise requirements (MoSCoW, value vs effort)?",
            "Describe a process you mapped (flowchart or BPMN) and the improvement you found.",
            "How do you handle scope creep and changing requirements?",
            "How do you plan and run user acceptance testing (UAT)?",
            "SQL basics: how would you validate data to confirm a requirement?",
            "Agile vs waterfall: where does the BA fit in a scrum team?",
        ],
        "role": [
            "Describe a time requirements were unclear and how you resolved it.",
            "How do you document and communicate requirements to developers and testers?",
            "How do you manage two senior stakeholders who want conflicting things?",
        ],
        "practice": [
            "Pick an app feature and write a mini BRD, 5 user stories with acceptance criteria and a process flow.",
            "Do 15 SQL practice queries on joins and aggregation.",
            "Run a mock stakeholder interview with a friend and write the requirements from it.",
        ],
        "resources": [R("Bridging the Gap (BA articles)", "https://www.bridging-the-gap.com/"), R("Atlassian: agile guide", "https://www.atlassian.com/agile"),
                      R("Atlassian: user stories", "https://www.atlassian.com/agile/project-management/user-stories"), R("Jira guides", "https://www.atlassian.com/software/jira/guides"),
                      R("SQLBolt interactive SQL", "https://sqlbolt.com/"), R("Exceljet", "https://www.exceljet.net/"),
                      R("Search: BABOK guide overview", "https://www.google.com/search?q=BABOK+guide+overview")],
    },
    "pm": {
        "label": "Product manager",
        "core": ["Product sense and design", "Metrics and prioritisation", "Execution and working with engineering", "Strategy", "Behavioural stories"],
        "process": [
            "Recruiter screen.",
            "Product sense round: design or improve a product.",
            "Execution and metrics round: diagnose a drop, prioritise, define success.",
            "Technical or analytical round (depends on the company).",
            "Leadership and behavioural round, then HR.",
        ],
        "technical": [
            "Tell me about a product you love. Who is it for, what would you improve and how would you measure it?",
            "How do you prioritise a roadmap with limited engineering capacity (RICE, MoSCoW, value vs effort)?",
            "Design a product for a specific user group: users, pain points, solutions, success metrics.",
            "A key metric is down 10%. How do you investigate?",
            "How do you work with engineers and designers when you disagree on scope?",
            "Write a short PRD outline or a user story with acceptance criteria.",
            "Estimation: how many X are there in Y? Structure your approach.",
            "How do you decide to build, buy or partner?",
        ],
        "role": [
            "Tell me about a time you used data to change a decision.",
            "Tell me about a product decision that went wrong.",
            "How would you handle an executive asking for a feature you think is wrong?",
        ],
        "practice": [
            "Do one product design and one metrics question a day using a fixed framework, out loud.",
            "Write a one-page PRD for a feature of this company's product.",
            "Teardown three products: users, value, metrics, and what you would change.",
        ],
        "resources": [R("Lenny's Newsletter", "https://www.lennysnewsletter.com/"), R("ProductPlan learn", "https://www.productplan.com/learn/"), R("Product School blog", "https://www.productschool.com/blog"),
                      R("Y Combinator startup library", "https://www.ycombinator.com/library"), R("roadmap.sh: product manager", "https://roadmap.sh/product-manager"),
                      R("Mixpanel blog", "https://mixpanel.com/blog/"), R("Atlassian: agile guide", "https://www.atlassian.com/agile")],
    },
    "design": {
        "label": "UI/UX / product designer",
        "core": ["Portfolio storytelling", "UX process and research", "UI craft and design systems", "Accessibility", "Collaboration with engineers and PMs"],
        "process": [
            "Recruiter screen and portfolio review.",
            "Portfolio presentation: 2-3 case studies in depth.",
            "Design exercise or whiteboard challenge.",
            "Collaboration round with product and engineering.",
            "Hiring manager and HR rounds.",
        ],
        "technical": [
            "Walk me through a project from research to final UI: your process and decisions.",
            "How do you choose between two design directions? How do you use feedback and data?",
            "Explain information architecture and how you test it (card sorting, tree testing).",
            "How do you design for accessibility (contrast, focus order, screen readers)?",
            "Critique a popular app screen: what works, what does not, what would you change?",
            "How do you work with developers: handoff, design systems, responsive behaviour?",
            "How do you plan a usability test and what do you do with the results?",
            "How do you handle stakeholder feedback that conflicts with user research?",
        ],
        "role": [
            "Which of your projects had measurable impact, and how did you measure it?",
            "Describe a design you changed after user testing.",
            "How do you decide when a design is done?",
        ],
        "practice": [
            "Rehearse each case study in 5 minutes: problem, your role, process, outcome, learning.",
            "Do two timed design challenges (60 minutes each) and write down your reasoning.",
            "Audit one app for accessibility issues using WCAG basics.",
        ],
        "resources": [R("Nielsen Norman Group articles", "https://www.nngroup.com/articles/"), R("Figma: learn design", "https://www.figma.com/resources/learn-design/"),
                      R("Laws of UX", "https://lawsofux.com/"), R("Interaction Design Foundation", "https://www.interaction-design.org/literature"),
                      R("Apple Human Interface Guidelines", "https://developer.apple.com/design/human-interface-guidelines/"), R("roadmap.sh: UX design", "https://roadmap.sh/ux-design")],
    },
    "solutions": {
        "label": "Solutions / support engineer",
        "core": ["APIs and HTTP debugging", "SQL and logs for root-cause analysis", "Customer communication", "Product knowledge", "Scripting basics"],
        "process": [
            "Recruiter screen.",
            "Technical troubleshooting round: APIs, logs, SQL.",
            "Customer scenario or role-play: handle a tough customer or run a demo.",
            "Product and integration case study.",
            "Hiring manager and HR rounds.",
        ],
        "technical": [
            "Explain our product to a non-technical customer in two minutes.",
            "A customer's integration returns 500 errors. How do you troubleshoot and communicate?",
            "How do you debug a failing API request (status codes, headers, auth, payloads)?",
            "Webhooks, OAuth and API keys: explain each simply.",
            "How do you find a root cause from logs and database queries?",
            "How would you run a technical demo or proof of concept?",
            "How do you balance customer asks with product limitations and feed back to product and engineering?",
        ],
        "role": [
            "Describe a time you turned an unhappy customer around.",
            "How do you prioritise multiple urgent tickets?",
            "How do you document a fix so others can reuse it?",
        ],
        "practice": [
            "Reproduce and diagnose five API errors using Postman and curl.",
            "Write 10 SQL queries against a sample database to answer support-style questions.",
            "Record yourself giving a 5-minute demo of a product and critique it.",
        ],
        "resources": [R("Postman learning center", "https://learning.postman.com/"), R("MDN: HTTP", "https://developer.mozilla.org/en-US/docs/Web/HTTP"),
                      R("REST API tutorial", "https://restfulapi.net/"), R("SQLBolt interactive SQL", "https://sqlbolt.com/"), R("roadmap.sh: API design", "https://roadmap.sh/api-design"),
                      R("Linux Journey", "https://www.linuxjourney.com/")],
    },
}

# ---- skills ----------------------------------------------------------------------------------------------------
FAMILIES.update({
    "sre": {
        "label": "Site reliability engineer",
        "core": ["Linux and networking", "Observability: metrics, logs and traces", "SLIs, SLOs and incident response", "Automation and infrastructure as code", "Distributed systems and capacity planning"],
        "process": [
            "Recruiter screen.",
            "Coding or scripting round (Python, Go or bash): parse logs, automate a task.",
            "Linux and troubleshooting round: networking, processes, debugging a slow or failing service.",
            "System design focused on reliability: scaling, failure modes, monitoring, deployment safety.",
            "Incident and behavioural round, then hiring manager and HR.",
        ],
        "technical": [
            "Explain SLIs, SLOs and error budgets. How would you choose them for a checkout service?",
            "A service's p99 latency doubled after a deploy. Walk through your investigation.",
            "How do you design alerting that pages on symptoms rather than causes and avoids alert fatigue?",
            "Linux: how do you find what is using CPU, memory, disk I/O or file descriptors on a machine?",
            "Explain how a request moves through DNS, a load balancer, TLS and your service. Where can it fail?",
            "What goes into a blameless post-incident review?",
            "How do you deploy safely: canary, blue-green, feature flags, automatic rollback?",
            "Capacity planning: how do you know when to scale and what do you measure?",
            "Write a script that parses a log file and reports the top error types.",
            "How do you make a single point of failure resilient (replication, failover, backpressure, retries with jitter)?",
        ],
        "role": [
            "Describe the worst incident you handled: detection, mitigation, root cause and follow-ups.",
            "How do you reduce toil? Give an example of something you automated.",
            "How do you balance feature velocity against reliability work?",
        ],
        "practice": [
            "Instrument a small service with Prometheus metrics and a Grafana dashboard, then define an SLO and an alert.",
            "Run a game day: break a dependency on purpose and practise diagnosing it with logs and metrics.",
            "Write a runbook for one failure mode of a service you know.",
        ],
        "resources": [R("Google SRE book", "https://sre.google/sre-book/table-of-contents/"), R("Google SRE workbook", "https://sre.google/workbook/table-of-contents/"),
                      R("Prometheus overview", "https://prometheus.io/docs/introduction/overview/"), R("Grafana documentation", "https://grafana.com/docs/"),
                      R("OpenTelemetry docs", "https://opentelemetry.io/docs/"), R("PagerDuty incident response guide", "https://response.pagerduty.com/"),
                      R("Linux Journey", "https://www.linuxjourney.com/"), R("Kubernetes tutorials", "https://kubernetes.io/docs/tutorials/"), R("roadmap.sh: DevOps", "https://roadmap.sh/devops")],
    },
    "security": {
        "label": "Security engineer",
        "core": ["Web and API security (OWASP Top 10)", "Authentication, authorisation and cryptography basics", "Threat modelling", "Networking and cloud security", "Secure coding and code review"],
        "process": [
            "Recruiter screen.",
            "Security fundamentals and a coding screen.",
            "Deep-dive in the team's area: application, cloud or infrastructure security.",
            "Scenario round: threat-model a feature or respond to an incident.",
            "Hiring manager and HR rounds.",
        ],
        "technical": [
            "Walk through the OWASP Top 10 and give a real example of SQL injection, XSS and CSRF and how each is prevented.",
            "How do you threat-model a new feature? Describe STRIDE or a similar approach.",
            "Symmetric vs asymmetric encryption, hashing vs encryption, and how TLS sets up a secure connection.",
            "How should passwords be stored? Why use a salt and a slow hash?",
            "Explain OAuth 2.0 and OpenID Connect and common mistakes when implementing them.",
            "What are SSRF and insecure deserialization and how do you mitigate them?",
            "How would you secure a cloud environment (least-privilege IAM, segmentation, secrets, logging)?",
            "You find a critical vulnerability in production. What do you do in the first hour?",
            "Review a code snippet for vulnerabilities; be ready to read unfamiliar code and reason about it.",
        ],
        "role": [
            "Describe a vulnerability you found or fixed and how you prioritised it.",
            "How do you get developers to fix security issues without slowing them down?",
            "How do you keep up with new vulnerabilities and threats?",
        ],
        "practice": [
            "Complete PortSwigger Web Security Academy labs on SQL injection, XSS and access control.",
            "Threat-model a login and payment flow and write the top five risks with mitigations.",
            "Practise reviewing small vulnerable code samples in your main language.",
        ],
        "resources": [R("PortSwigger Web Security Academy", "https://portswigger.net/web-security"), R("OWASP Top Ten", "https://owasp.org/www-project-top-ten/"),
                      R("OWASP cheat sheets", "https://cheatsheetseries.owasp.org/"), R("roadmap.sh: cyber security", "https://roadmap.sh/cyber-security"),
                      R("Cloudflare learning: security", "https://www.cloudflare.com/learning/security/what-is-information-security/")] + _DSA[:1],
    },
    "embedded": {
        "label": "Embedded / firmware engineer",
        "core": ["C and C++ in depth", "Microcontroller basics: memory, interrupts, timers", "Communication protocols (I2C, SPI, UART, CAN)", "RTOS concepts", "Debugging with logic analysers, oscilloscopes and JTAG"],
        "process": [
            "Recruiter screen.",
            "C or C++ coding round with bit manipulation and pointers.",
            "Embedded concepts round: interrupts, memory, RTOS, protocols.",
            "Hardware and debugging scenario round.",
            "Hiring manager and HR rounds.",
        ],
        "technical": [
            "What does `volatile` do and when must you use it? Give an example with an interrupt flag.",
            "Stack vs heap in an embedded system, and why dynamic allocation is often avoided.",
            "What is an interrupt service routine? What should and should not be done inside one?",
            "Write functions to set, clear, toggle and test a bit; reverse the bits of a byte; count set bits.",
            "Compare I2C, SPI and UART: wires, speed, addressing and typical uses.",
            "What is a race condition in firmware and how do mutexes, semaphores and disabling interrupts relate to it?",
            "Explain RTOS tasks and priorities, priority inversion and how priority inheritance helps.",
            "How does a bootloader work? How would you do a safe over-the-air firmware update?",
            "A device hangs after several hours of operation. How do you debug it?",
        ],
        "role": [
            "Describe a hardware bring-up or a hard-to-find bug you solved.",
            "How do you test firmware without the hardware (simulators, unit tests, hardware-in-the-loop)?",
            "How do you reduce memory use and power consumption?",
        ],
        "practice": [
            "Write a small driver for a sensor over I2C or SPI and test it.",
            "Implement a ring buffer and a state machine in C with unit tests.",
            "Practise 15 bit-manipulation and pointer problems.",
        ],
        "resources": [R("roadmap.sh: C++", "https://roadmap.sh/cpp"), R("learncpp.com", "https://www.learncpp.com/"), R("Memfault Interrupt blog", "https://interrupt.memfault.com/blog"),
                      R("FreeRTOS documentation", "https://www.freertos.org/Documentation/00-Overview")] + _FUNDAMENTALS[:2],
    },
    "tpm": {
        "label": "Technical program / project manager",
        "core": ["Program planning and dependency management", "Risk management and escalation", "Technical fluency to work with engineers", "Agile delivery and metrics", "Stakeholder communication"],
        "process": [
            "Recruiter screen.",
            "Program-execution case: plan a cross-team launch.",
            "Technical depth round: system basics and trade-offs.",
            "Behavioural and leadership round.",
            "Hiring manager and HR rounds.",
        ],
        "technical": [
            "Walk me through how you would plan and run a cross-team launch with many dependencies.",
            "How do you identify, track and communicate risks? Describe one that became a real problem.",
            "A key engineering team says they will miss the deadline. What do you do?",
            "How do you estimate and set milestones when requirements are uncertain?",
            "Agile, Scrum and Kanban: what are the differences and when would you use each?",
            "Which metrics do you use to track program health (velocity, burn-up, cycle time, defect rates)?",
            "Explain a system you worked on to a non-technical executive, then to an engineer.",
            "How do you run a good status update, a retrospective and a post-mortem?",
        ],
        "role": [
            "Tell me about the most complex program you delivered and what you would change.",
            "Describe a conflict between two teams and how you resolved it.",
            "How do you say no to scope creep while keeping stakeholders happy?",
        ],
        "practice": [
            "Write a one-page program plan with milestones, dependencies, risks and owners for a feature launch.",
            "Practise a five-minute executive status update on an imaginary project.",
            "Draw the architecture of a product you use and list where it could fail.",
        ],
        "resources": [R("Atlassian: project management", "https://www.atlassian.com/agile/project-management"), R("Atlassian: agile guide", "https://www.atlassian.com/agile"),
                      R("PMI learning", "https://www.pmi.org/learning"), R("roadmap.sh: engineering manager", "https://roadmap.sh/engineering-manager"),
                      R("Jira guides", "https://www.atlassian.com/software/jira/guides")],
    },
})

_S = {}


def _skill(names, questions, resources):
    for n in names.split("|"):
        _S[n] = {"questions": questions, "resources": resources}


_skill("python", ["Explain Python's GIL and how it affects multithreading.", "Mutable vs immutable types; what are decorators and generators?"],
       [R("Python tutorial", "https://docs.python.org/3/tutorial/"), R("roadmap.sh: Python", "https://roadmap.sh/python")])
_skill("java", ["Explain the JVM memory model and garbage collection; == vs equals().", "HashMap internals; HashMap vs ConcurrentHashMap."],
       [R("dev.java learn", "https://dev.java/learn/"), R("roadmap.sh: Java", "https://roadmap.sh/java")])
_skill("javascript", ["Explain closures, the event loop and promises vs async/await.", "What does `this` refer to in different contexts? Explain prototypes."],
       [R("javascript.info", "https://javascript.info/"), R("roadmap.sh: JavaScript", "https://roadmap.sh/javascript")])
_skill("typescript", ["Interfaces vs types; generics; union types and narrowing.", "`unknown` vs `any`; what does strict mode give you?"],
       [R("TypeScript docs", "https://www.typescriptlang.org/docs/"), R("roadmap.sh: TypeScript", "https://roadmap.sh/typescript")])
_skill("react|next.js|redux", ["How does reconciliation work and how do you avoid unnecessary re-renders?", "useState vs useReducer vs context: when do you use each?"],
       [R("React docs: learn", "https://react.dev/learn"), R("Next.js learn", "https://nextjs.org/learn"), R("roadmap.sh: React", "https://roadmap.sh/react")])
_skill("angular", ["Explain change detection, dependency injection and RxJS observables vs promises."], [R("Angular tutorials", "https://angular.dev/tutorials"), R("roadmap.sh: Angular", "https://roadmap.sh/angular")])
_skill("vue", ["Explain Vue's reactivity, computed vs watch, and component communication."], [R("Vue tutorial", "https://vuejs.org/tutorial/"), R("roadmap.sh: Vue", "https://roadmap.sh/vue")])
_skill("node.js|nestjs", ["Explain the Node event loop and how Node handles concurrency; streams and backpressure."],
       [R("Node.js learn", "https://nodejs.org/en/learn"), R("roadmap.sh: Node.js", "https://roadmap.sh/nodejs")])
_skill("express", ["Middleware order and error handling in Express."], [R("Express guide", "https://expressjs.com/en/starter/installing.html")])
_skill("fastapi", ["How does FastAPI use type hints and dependency injection? async vs sync endpoints."], [R("FastAPI tutorial", "https://fastapi.tiangolo.com/tutorial/")])
_skill("django", ["Django request lifecycle; select_related vs prefetch_related; migrations."], [R("Django tutorial", "https://docs.djangoproject.com/en/stable/intro/tutorial01/")])
_skill("flask", ["Application vs request context; blueprints; structuring a Flask app."], [R("Flask tutorial", "https://flask.palletsprojects.com/en/stable/tutorial/")])
_skill("spring|spring boot|hibernate", ["Dependency injection and bean lifecycle; how does Spring Boot auto-configuration work?"],
       [R("Spring guides", "https://spring.io/guides"), R("roadmap.sh: Spring Boot", "https://roadmap.sh/spring-boot")])
_skill("go", ["Goroutines vs threads; channels and select; error-handling idioms."], [R("A Tour of Go", "https://go.dev/tour/"), R("roadmap.sh: Go", "https://roadmap.sh/golang")])
_skill("sql|mysql|oracle", ["Joins, GROUP BY vs window functions, index usage. Write a query for the Nth highest value.", "What are transactions and isolation levels?"],
       [R("SQLBolt interactive SQL", "https://sqlbolt.com/"), R("Mode SQL tutorial", "https://mode.com/sql-tutorial/")])
_skill("postgresql", ["MVCC, B-tree vs GIN indexes, reading EXPLAIN ANALYZE."], [R("PostgreSQL tutorial", "https://www.postgresqltutorial.com/"), R("roadmap.sh: PostgreSQL", "https://roadmap.sh/postgresql-dba")])
_skill("mongodb|nosql|dynamodb|cassandra", ["Document modelling: embed vs reference; indexes and aggregation; consistency trade-offs."],
       [R("MongoDB tutorials", "https://www.mongodb.com/docs/manual/tutorial/"), R("roadmap.sh: MongoDB", "https://roadmap.sh/mongodb")])
_skill("redis", ["Data structures and use cases (cache, rate limit, queue); eviction policies; persistence."], [R("Redis docs", "https://redis.io/docs/latest/"), R("roadmap.sh: Redis", "https://roadmap.sh/redis")])
_skill("kafka|rabbitmq", ["Topics, partitions and consumer groups; delivery guarantees; ordering."], [R("Kafka introduction", "https://kafka.apache.org/intro")])
_skill("docker", ["Image vs container; layers and caching; multi-stage builds; networking and volumes."], [R("Docker get started", "https://docs.docker.com/get-started/"), R("roadmap.sh: Docker", "https://roadmap.sh/docker")])
_skill("kubernetes", ["Pods, Deployments, Services; liveness vs readiness probes; scaling."], [R("Kubernetes tutorials", "https://kubernetes.io/docs/tutorials/"), R("roadmap.sh: Kubernetes", "https://roadmap.sh/kubernetes")])
_skill("aws", ["EC2 vs Lambda vs ECS; S3 storage classes; IAM roles vs users; VPC basics."], [R("AWS getting started", "https://aws.amazon.com/getting-started/"), R("roadmap.sh: AWS", "https://roadmap.sh/aws")])
_skill("azure", ["Core Azure services, resource groups and Azure AD basics."], [R("Microsoft Learn: Azure training", "https://learn.microsoft.com/en-us/training/azure/")])
_skill("gcp", ["Compute Engine vs Cloud Run vs GKE; IAM; BigQuery basics."], [R("Google Cloud training", "https://cloud.google.com/learn/training")])
_skill("terraform|ansible", ["State file, plan/apply, modules and remote backends; drift."], [R("Terraform tutorials", "https://developer.hashicorp.com/terraform/tutorials"), R("roadmap.sh: Terraform", "https://roadmap.sh/terraform")])
_skill("git|github actions|jenkins|ci/cd", ["Merge vs rebase; reset vs revert; design a CI/CD pipeline with a rollback."],
       [R("Pro Git book", "https://git-scm.com/book/en/v2"), R("GitHub Actions docs", "https://docs.github.com/en/actions"), R("roadmap.sh: Git and GitHub", "https://roadmap.sh/git-github")])
_skill("linux|bash|nginx", ["Processes, permissions and pipes; how do you troubleshoot high CPU or disk usage?"], [R("Linux Journey", "https://www.linuxjourney.com/"), R("roadmap.sh: Linux", "https://roadmap.sh/linux")])
_skill("rest|grpc", ["Idempotency, status codes, pagination and versioning in REST."], [R("REST API tutorial", "https://restfulapi.net/"), R("MDN: HTTP", "https://developer.mozilla.org/en-US/docs/Web/HTTP")])
_skill("graphql", ["Queries vs mutations vs subscriptions; N+1 and DataLoader; trade-offs vs REST."], [R("GraphQL learn", "https://graphql.org/learn/")])
_skill("microservices", ["Monolith vs microservices; service communication; data consistency (saga); observability."], [R("roadmap.sh: software design and architecture", "https://roadmap.sh/software-design-architecture")] + _SYSTEM_DESIGN[:1])
_skill("system design", ["Design a URL shortener, chat or news feed: requirements, capacity, data model, scaling and trade-offs."], _SYSTEM_DESIGN)
_skill("data structures|algorithms", ["When do you use a hash map vs a tree vs a heap? State the complexities.", "Binary search variants, BFS/DFS, DP basics, sorting trade-offs."], _DSA[:2])
_skill("oop", ["Explain the SOLID principles with examples; composition vs inheritance."], [R("Refactoring Guru: design patterns", "https://refactoring.guru/design-patterns")])
_skill("selenium", ["Explicit vs implicit waits; Page Object Model; locator strategies."], [R("Selenium documentation", "https://www.selenium.dev/documentation/")])
_skill("playwright", ["Auto-waiting, fixtures and parallelism; Playwright vs Selenium."], [R("Playwright docs", "https://playwright.dev/docs/intro")])
_skill("cypress", ["Cypress architecture and its limitations; intercepting network requests."], [R("Cypress docs", "https://docs.cypress.io/")])
_skill("postman|api testing", ["Collections, environments, test scripts and chaining requests."], [R("Postman learning center", "https://learning.postman.com/")])
_skill("pytest", ["Fixtures, parametrisation and mocking in pytest."], [R("pytest docs", "https://docs.pytest.org/en/stable/")])
_skill("junit|testng", ["Annotations, assertions, parameterised tests; mocking with Mockito."], [R("JUnit 5 user guide", "https://junit.org/junit5/docs/current/user-guide/")])
_skill("jest", ["Mocking modules and timers; snapshot tests; testing async code."], [R("Jest docs", "https://jestjs.io/docs/getting-started")])
_skill("testing|manual testing|automation testing|regression testing|test cases|tdd|bdd|cucumber", ["Unit vs integration vs end-to-end tests; what makes a test flaky and how do you fix it?"],
       [R("Ministry of Testing", "https://www.ministryoftesting.com/"), R("ISTQB", "https://www.istqb.org/")])
_skill("android|jetpack compose|kotlin", ["Lifecycle, ViewModel, coroutines and Flow, Compose basics."], [R("Android developer courses", "https://developer.android.com/courses"), R("Kotlin docs", "https://kotlinlang.org/docs/getting-started.html"), R("roadmap.sh: Android", "https://roadmap.sh/android")])
_skill("ios|swift|swiftui", ["ARC and memory management; SwiftUI vs UIKit; async/await and Combine."], [R("SwiftUI tutorials", "https://developer.apple.com/tutorials/swiftui"), R("roadmap.sh: iOS", "https://roadmap.sh/ios")])
_skill("flutter", ["Widget tree; stateful vs stateless; state management (Provider, Bloc)."], [R("Flutter docs", "https://docs.flutter.dev/"), R("roadmap.sh: Flutter", "https://roadmap.sh/flutter")])
_skill("react native", ["Old bridge vs new architecture; list performance; native modules."], [R("React Native docs", "https://reactnative.dev/docs/getting-started")])
_skill("machine learning|deep learning|tensorflow|nlp|llm", ["Bias-variance, evaluation metrics, regularisation, data leakage."], [R("Google machine learning crash course", "https://developers.google.com/machine-learning/crash-course"), R("scikit-learn user guide", "https://scikit-learn.org/stable/user_guide.html")])
_skill("pytorch", ["Backpropagation, optimisers, batch norm, remedies for overfitting."], [R("PyTorch tutorials", "https://pytorch.org/tutorials/")])
_skill("pandas|numpy", ["groupby, merge and pivot; handling missing data; vectorisation vs apply."], [R("pandas getting started", "https://pandas.pydata.org/docs/getting_started/"), R("Kaggle Learn", "https://www.kaggle.com/learn")])
_skill("spark|snowflake", ["RDDs vs DataFrames; shuffles, partitioning and data skew."], [R("Spark docs", "https://spark.apache.org/docs/latest/")])
_skill("airflow|etl", ["DAGs, operators, retries and idempotent loads; ETL vs ELT."], [R("Airflow docs", "https://airflow.apache.org/docs/"), R("roadmap.sh: data engineer", "https://roadmap.sh/data-engineer")])
_skill("excel|vba", ["VLOOKUP/XLOOKUP vs INDEX-MATCH; pivot tables; array formulas."], [R("Exceljet", "https://www.exceljet.net/")])
_skill("tableau|looker|dashboards|data visualization|data analysis", ["Dimensions vs measures; calculated fields; choosing the right chart; live vs extract."],
       [R("Tableau training", "https://www.tableau.com/learn/training"), R("roadmap.sh: data analyst", "https://roadmap.sh/data-analyst")])
_skill("power bi", ["DAX basics (CALCULATE, filter context); data modelling; Import vs DirectQuery."], [R("Power BI documentation", "https://learn.microsoft.com/en-us/power-bi/")])
_skill("a/b testing|statistics|sas", ["Sample size, significance, sample ratio mismatch, peeking."], [R("Khan Academy: statistics and probability", "https://www.khanacademy.org/math/statistics-probability")])
_skill("product analytics|mixpanel|amplitude|google analytics", ["Funnels, retention and cohorts; designing an event taxonomy."], [R("Amplitude Academy", "https://amplitude.com/academy"), R("Mixpanel blog", "https://mixpanel.com/blog/")])
_skill("figma|wireframing|prototyping|user research|design systems|adobe xd", ["Components and variants; auto layout; design handoff; how you validate designs with users."],
       [R("Figma: learn design", "https://www.figma.com/resources/learn-design/"), R("Nielsen Norman Group articles", "https://www.nngroup.com/articles/")])
_skill("agile|scrum|jira|confluence", ["Scrum roles and ceremonies; story points; definition of done."], [R("Atlassian: agile guide", "https://www.atlassian.com/agile"), R("Jira guides", "https://www.atlassian.com/software/jira/guides")])
_skill("user stories|requirements gathering|business analysis|process mapping|stakeholder management|sdlc|uml|product roadmap",
       ["Write a user story with acceptance criteria; how do you manage stakeholder conflicts and changing requirements?"],
       [R("Atlassian: user stories", "https://www.atlassian.com/agile/project-management/user-stories"), R("Bridging the Gap (BA articles)", "https://www.bridging-the-gap.com/")])

_skill("prometheus|grafana|datadog|splunk|opentelemetry|observability", ["Metrics vs logs vs traces: when do you use each, and what makes a good alert?"],
       [R("Prometheus overview", "https://prometheus.io/docs/introduction/overview/"), R("Grafana documentation", "https://grafana.com/docs/"), R("OpenTelemetry docs", "https://opentelemetry.io/docs/")])
_skill("helm|istio|argo cd", ["How do you roll out and roll back a Kubernetes release with Helm or GitOps?"], [R("Helm docs", "https://helm.sh/docs/"), R("Argo CD docs", "https://argo-cd.readthedocs.io/en/stable/")])
_skill("owasp|penetration testing|threat modeling|siem|encryption|iam", ["Name the OWASP Top 10 categories and how to prevent two of them.", "How would you threat-model a new feature?"],
       [R("OWASP Top Ten", "https://owasp.org/www-project-top-ten/"), R("OWASP cheat sheets", "https://cheatsheetseries.owasp.org/"), R("PortSwigger Web Security Academy", "https://portswigger.net/web-security")])
_skill("rtos|firmware|i2c|spi|uart", ["Compare I2C, SPI and UART; what is priority inversion in an RTOS?"],
       [R("FreeRTOS documentation", "https://www.freertos.org/Documentation/00-Overview"), R("Memfault Interrupt blog", "https://interrupt.memfault.com/blog")])

SKILLS = _S

# ---- behavioural, questions to ask ----------------------------------------------------------------------------
BEHAVIOURAL = [
    "Tell me about yourself and why this role.",
    "Describe a project you are proud of. What was your specific contribution and impact?",
    "Tell me about a time you faced a technical challenge you did not know how to solve. What did you do?",
    "Describe a conflict or disagreement with a teammate and how you resolved it.",
    "Tell me about a time you failed or made a mistake. What did you learn?",
    "Describe a time you had to learn something new quickly.",
    "Tell me about a time you took initiative or went beyond your assignment.",
    "Why do you want to work at this company and what do you know about its product?",
]

BEHAVIOURAL_RESOURCES = [
    R("The STAR interview method (The Muse)", "https://www.themuse.com/advice/star-interview-method"),
    R("Amazon leadership principles (a common behavioural framework)", "https://www.amazon.jobs/content/en/our-workplace/leadership-principles"),
]

QUESTIONS_TO_ASK = [
    "What does success look like in the first 3 and 6 months?",
    "What does the team's day-to-day look like, and how are tasks assigned and reviewed?",
    "What are the biggest technical or product challenges the team faces right now?",
    "How does the team handle on-call, deployments and quality?",
    "How do people grow here: mentoring, learning budget, promotion criteria?",
    "What are the next steps and timeline for the process?",
]

COMPENSATION_RESOURCES = [R("Levels.fyi", "https://www.levels.fyi/"), R("AmbitionBox (India salaries and reviews)", "https://www.ambitionbox.com/"), R("Glassdoor", "https://www.glassdoor.co.in/")]
