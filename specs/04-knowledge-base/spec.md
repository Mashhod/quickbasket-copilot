# Spec: Help center knowledge base

- Feature: 04 Knowledge base (Phase 2)
- Status: Done
<!-- Draft = being written. Checked = you checked it against the brief. Done = merged. -->

> A spec says WHAT and WHY. Do not write code, file names or libraries here.

## 1. Goal
<!-- Why do we need this feature, and who uses it? 2 or 3 lines. -->
QuickBasket customers ask common questions (delivery, refunds, payments, login, products) on the website. The customer assistant needs reliable answers from QuickBasket's own help center so it can answer consistently, point to the source, and avoid guessing.

## 2. User stories
<!-- As a (user), I want (action), so that (reason). -->
- As a customer, I want help answers to come from QuickBasket's help center, so that I get accurate store policy information.
- As a customer, I want the assistant to show where an answer came from, so that I can trust it.
- As a support lead, I want weak or missing matches to be treated as "not found", so that the assistant does not guess.
- As a support lead, I want the help index rebuilt cleanly, so that search results stay up to date and do not contain duplicates.

## 3. Rules
<!-- Use the numbers from CLIENT-BRIEF.md. Write each rule in your own words. -->
- K1: The help center pages in `data/help/` are the only source for help/policy answers in the customer assistant. (Phase 1 staff copilot still uses its existing policy source.)
- K2: Each help page is split by its headings into chunks. A section that is too long is split again into smaller chunks (max 800 characters) with a small overlap. Every chunk keeps its page file, page title, and section heading.
- K3: Every chunk is converted into an embedding using the embedding model named in settings. Search questions use the same embedding model.
- K4: Chunks and their embeddings are stored in Pinecone (vector database; client change request replaced Qdrant with Pinecone) in the configured index named in settings. The Pinecone index is used through the configured server-side setup.
- K5: A rebuild command clears the existing index/collection, creates it again, and stores every chunk. It reports the number of pages and chunks. Running rebuild twice gives the same numbers (no duplicates).
- K6: Searching the help center returns the 3 best matching chunks, best first. Each result includes the chunk text, its source (for example `Refund policy > Fresh items`), and its score.
- K7: If even the best result score is below the configured cutoff, the search returns "not found" instead of weak/low-confidence results.
- K8: If the help center search service cannot be reached or fails, the search returns a clear error result and never crashes the app.

## 4. Acceptance criteria
<!-- At least one for every rule. Use Given / When / Then with real numbers. Each one becomes a test. -->
- K1-a: Given the help center contains the page "Delivery times and fees" with the section "Delivery fee" stating "The delivery fee is Rs 150 per order. Delivery is free when the items in your order cost Rs 5,000 or more.", when a customer asks "How much is the delivery fee?", then the answer source is that help-center content and no other source is used for the policy answer.
- K2-a: Given the help page "Refund policy" has the sections "Who can get a refund", "Reasons we accept", "How refunds are approved", and "How refunds are paid", when the page is prepared for search, then it produces chunks that each keep the page title "Refund policy" and the matching section heading (for example "How refunds are paid").
- K2-b: Given a help section longer than 800 characters, when it is prepared for search, then it is split into more than one chunk, each chunk is at most 800 characters, adjacent chunks have a small overlap, and each chunk still keeps the same page file, page title, and section heading.
- K3-a: Given the chunk "Delivery times and fees > Delivery fee" with text "The delivery fee is Rs 150 per order. Delivery is free when the items in your order cost Rs 5,000 or more.", when the index is built and later a user searches "Is delivery free for big orders?", then the chunk embedding and the search query embedding are created with the same configured embedding model.
- K4-a: Given the configured Pinecone index name is `quickbasket_help` and the 20 help pages in `data/help/` have been prepared as chunks, when the index is built, then those chunks and their embeddings are stored in that configured Pinecone index so they can be searched later.
- K4-b: Given Pinecone credentials and index settings are configured for the project, when the index is built or searched, then the configured Pinecone index is used through the server-side setup (no direct browser/client access to Pinecone).
- K5-a: Given the help center contains 20 help pages, when the rebuild command runs, then it clears the existing Pinecone index contents, stores the help chunks again, and reports `pages = 20` and the total chunk count.
- K5-b: Given the rebuild command has already been run once and reported `pages = 20` with chunk count `N`, when the rebuild command runs again without changing `data/help/`, then it reports `pages = 20` and chunk count `N` again (no duplicates).
- K6-a: Given the help index is built, when a user searches "Do you deliver to Clifton?", then the search returns at most 3 chunks, best first, and each result includes text, a source such as "Delivery areas > Areas we deliver to", and a numeric score.
- K6-b: Given the help index is built, when a user searches "How do I log in to the chat?", then the top results include content from "Your account and logging in > Logging in to the chat" with the real text "Log in with your customer ID and the last 4 digits of your phone number."
- K7-a: Given the help index is built from the 20 pages in `data/help/` (including "Delivery times and fees" and "Refund policy", but no laptop-repair page) and the configured minimum score cutoff is `0.6`, when a user searches "Can you repair my laptop screen?" and the best matching chunk scores below `0.6`, then the search returns "not found" and does not return weak chunks.
- K8-a: Given the Pinecone/vector search service is unavailable or returns an error, when a user searches "What time do riders deliver?", then the search returns a clear error/not-available result and the application does not crash.

## 5. Edge cases
<!-- Unusual inputs or situations, and what should happen. -->
- Empty search query: return no useful results / not found (do not crash).
- Query with extra spaces/case differences (for example "  DELIVERY fee  "): search still works normally.
- Help page with no `##` section heading: the page is still indexed with a sensible fallback heading/title so content is not lost.
- Very short help section: remains its own chunk (no empty chunks).
- A section exactly at or slightly over 800 characters: split only when needed; no chunk exceeds 800 characters.
- Rebuild when the Pinecone index/collection does not exist yet: rebuild creates it and succeeds.
- Pinecone index has stale data from an older build: rebuild clears it before storing new chunks.
- Search service timeout/network failure: return clear error result (K8), no crash.
- Best score is exactly equal to cutoff: treat as acceptable match (returned, not "not found").

## 6. Not included
- Answer generation/chatbot behavior (Feature 5).
- Website UI for search/chat (Feature 7).
- Uploading or editing help pages from a website.
- Using customer messages, order notes, or model output as help-center source content.
- Real customer data.
- Changing Phase 1 staff-copilot behavior.

## 7. Questions and client answers
| Question | Client's answer |
|---|---|
| The Phase 2 brief/tech requirements mention Qdrant, but `AGENTS.md` P2-4 says "Pinecone only". Which vector DB is the contract for Feature 4? | Client change request: use **Pinecone** (not Qdrant). AGENTS.md updated accordingly. |
| When best score is exactly equal to `MIN_SCORE` (e.g. `0.6`), should it be returned as a match or treated as "not found"? | Match (score equal to cutoff is acceptable / returned). |
| Should `search` return an error field/message shape exactly as in TECH-REQ (`found/results/error`) in the spec, or keep spec implementation-agnostic? | Spec stays implementation-agnostic (WHAT/WHY); contract names remain in TECH-REQUIREMENTS-PHASE-2.md. |

## 8. Change log
- v1 (2026-12-22): first draft for Feature 4 (K1-K8) using real `data/help/` examples.
- v2 (2026-12-22): clarified Pinecone (change request from Qdrant) and cutoff-equals-match decision.
- v3 (2026-12-22): Feature 4 complete — `uv run pytest` green (127 passed), status Done.
