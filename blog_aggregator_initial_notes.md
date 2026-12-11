Purpose:
- personal use
- Goal: centralized place to read blog articles + find new high quality articles

Features:
- Ranking/rating system
	- LLM-based
	- calculate scores like:
		- sensationalism
		- sales-pitch / selling something
		- relevance
			- relevant to what?
			- specific topics (multiple scores)?
			- a collection of topics (one score)?
			- a personal profile?
				- add/update over time?
			- start with something simple: relevance to building agents (evals, tooling, architecture)
		- more...?
- Based on RSS feeds
	- start from current feeds i'm following
	- rate new articles for prioritization
	- backfill on previous articles
	- build profiles of feed authors?
- Suggestions:
	- Look at links inside articles for suggestions
		- will need to categorize -- does the link point at an article?
	- run ratings and suggest new articles to read
	- topic labeling? 
	- option to save article (add to library?)
	- option to add feed
- Web search:
	- cast a wider net -- bring in articles i would otherwise miss
	- expect lower precision -- filtering / suggestions are more expensive
	- from what sources?
- feedback:
	- I can give my own ratings on articles
	- my own version of the various scores
	- feedback can feed into prompt / other improvements
- summaries / why I would care
- UI:
	- 'your feed'
	- 'suggestions'
	- prioritize desktop
	- Progressive web app?
- Scale / cost
	- jev filter?

(note for later: Transfer some of this idea to job search -- job posting aggregator [[Job post aggregator]])

product questions:
- suggestions: does accepting them add one article to 'library' or add feed?
	- I think add to library -- add to library and add feed will be different options
- need to clarify terminology: feed (my feed vs specific RRS source feed)
	- maybe supersceded by the below
- framing: library vs feed w/ favorites vs ...
	- library:
		- keep only articles I want to save
		- sourced from: saved feeds, suggestions
		- views:
			- library
			- all feeds
			- individual feed
			- suggestions
			- (?) suggestions based on source (all feeds, individual feed, web)
	- feed aggregator:
	- What do ***I*** want?
		- a way to read and discover high-quality articles and sources
		- read: save for later / library
			- save vs favorite might be two different categories
			- mobile -- planning this as a browser app that lives on my computer, don't really want to set it up to be remove accessible -- but if I could copy my library to another app / feed (existing tool) that I could access that might be nice.
		- discover: suggestions (from feed + links + web)
			- goal: quickly identify if this is worth reading
			- feeds vs links -- feed should still be easily accessible even if irrelevant, links / webs don't need to be
			- do i need a 'mark irrelevant'?
			- do i need separate projects? (ie relevant/irrelevant to what)
				- or are these topics?
	- tldr this is a big product question I will need to grapple with but I think basic implementation can start before that and will likely help clarify
- when does ingestion happen?
	- on refresh?
	- on schedule?
		- on laptop, what if i shut down the container/app, or close the laptop

UI: need to think harder about what this looks like in practice
- library page
- feed page
	- aggregate all by default
	- filter by feed
	- other filters / search?
	- will i have separate all feeds vs one feed, with more detail (eg feed profile/summary) for individual feeds?
- suggestions page
- article pages
- landing page: list of library/suggestions/feeds, or, default to suggestions? (or feeds to start)
- do we need separate feed/suggestion pages? or one page with a 'boost suggestions' view?
- choose some style - could be a placeholder to start but don't use the default react thing

--- 

architecture / tech stack:
- python backend w/ fastapi
- react frontend
- database: ?
	- free
	- small, local - maybe sqllite
	- needs to handle text storage (mongo, other nosql?)
	- i like the flexibility of mongo -- don't need to migrate a collection to add fields
- repo layer for database read/write
- service layer: handle business logic (eg, llm calls happen here)
- FE -> API -> Service -> Repo -> database will be the general pattern
- LangChain/Langgraph
- LangSmith?
- Unit tests
- Playwright for e2e / claude QA?
	- Add later if needed, not on first pass
- FE: 
	- MUI components
	- tanstack queries
	- think more about architecture
	- I have less FE knowledge -- we will want to put strong skills in place first
- other libraries? look into:
	- article display
	- rss feed

open questions:
- text storage -- biggest will be articles. don't expect these to be that big or need chunking but should sample some to check
	- aim for 100k tokens max
- Will anything need langgraph?
	- maybe make llm features graph workflows by default, as opposed to a chain
	- though if everything is actually very straightforward
- Langsmith - necessary?
	- tracing: need to keep # of traces manageable, but will be valuable
	- evals: we probably will want some for prompt tuning
		- ratings actually look a lot like evals -- eval real article instead of llm generated
			- however -- ratings will probably be on a 1-5 scale -- i like to keep evals binary
		- the ratings themselves will need evals
		- evals after I have feedback in place -- would rather use real data instead of rely on synthetic, and will want a realistic sense of failure modes

---

initial feed sources:
- https://muratbuffalo.blogspot.com/
	- good mix of topics with some more relevant than others -- good test case to start with
- https://hamel.dev/
	- very focused on evals - good contrast to murat

---

collections / tables:
- document
- feed
- ratings (or, nested in document?) -- needs to be flexible to add more later
- suggestions
	- document
- feedback

db dependent, don't over-plan prematurely

---

feature roadmap:
- Pull articles from RSS feeds and display
	- Start with 1 feed as POC
- Add feeds manually
- summaries
- scoring / rating
- suggestions
- suggestions from links
- accepting feedback
- using feedback / evals
- suggestions from web


---

roadmap "tickets"
(not trying to fill this out completely right now -- just trying to get a sense of what early work will look like)
Most of what is listed here can get done before deciding a lot of the blocking product decisions

Pull articles from RSS feeds and display:
- Initial DB setup - feed and doc
- RSS -> DB (doc repo - write)
	- feed repo too?
- doc repo read + service + api
- FE
Add more feeds:
- feed service, api
- FE

---

plan outline:
- based on the above, identify open questions, then plan out implementation in roadmap order, and mark where open questions are blockers.
- prioritize in order:
	- tech stack
	- architecture
	- roadmap
	- Claude context setup (skills etc)
		- I want to move towards an 'agent orchestrated sdlc' workflow (plan/refine->implement->review->test->human approval->merge) but don't want to be premature -- will be driven by lessons learned on each ticket

---

Immediate todo:
- review the above requirements and build a tracker of tasks to work through with claude, starting with high level planning, tracking open questions, and moving towards setup
- Want to have a high level tracker + individual ticket / work items (need to plan that -- what tool to use for tickets? claude needs to interface directly)
- don't assuming anything is set in place -- take unambiguous items as strong suggestions but if they prevent a stronger implementation we can reconsider.