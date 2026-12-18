# Stage 3: building the graph

## What we built

A map of the simulated claims in Neo4j: 20,996 dots joined by 31,010 lines. You can click from a claim to its garage, and on to every other claim there. It holds no fraud answers and no names.

## How it works

1. **Rules** (`cypher/constraints.cypher`). Neo4j refuses two claims, garages, brokers, people or policyholders with the same ID.
2. **Load** (`graph/load.py` and `cypher/load_*.cypher`). Adds the claims, then joins each one to its garage, broker, policyholder and other people. It all happens in one transaction, so a failure leaves nothing half loaded.
3. **Check** (`graph/checks.py`). Works out from the files what should be there, reads back what is, and lists every difference.

## Words to know

| Word | Meaning here |
| --- | --- |
| Node | A dot: one claim, garage, broker, policyholder or person |
| Relationship | A line with a direction and a name, such as claim `REPAIRED_AT` garage |
| Property | A detail stored on a node or relationship, such as a claim's amount |
| Cypher | Neo4j's query language |
| Constraint | A rule the database enforces, such as "no two claims share an ID" |
| `MERGE` and `CREATE` | `MERGE` finds something or adds it if it is missing. `CREATE` always adds a new one |

## Choices we made

| Choice | Why | Cost |
| --- | --- | --- |
| Number people and leave out names | An invented name could match a real person | Finding a name means going back to the raw file |
| Stamp everything with its source file and `load_id` | Any fact can be traced back | Slightly more to store |
| Make `load_id` a fingerprint of the files | Loading the same files again changes nothing | It does not say when the load happened |
| Hold one dataset pair at a time | Both pairs reuse claim IDs, so mixing would join unrelated claims | The final pair needs a separate or emptied graph |
| Compare every item, not just totals | One missing and one wrong link would cancel out in a total | The check reads the whole graph |

## Limits

- The graph shows that claims are connected. It does not show that anyone did anything wrong.
- The checker proves that the graph matches the files, not that the files are right.
- Two people who share a name count as one, because the file gives nothing else to tell them apart.
- The simulator assigns garages, brokers and people at random, so there are no organised rings to find.

## Likely interview questions

**Why use a graph database when you found the same connections with tables?**
For this test, tables were enough. The graph makes connections easy to follow and show, which an investigator needs. Asking "what else is linked to this garage, and to those claims?" is a short query. I would not claim it makes the ranking better.

**What is the difference between `MERGE` and `CREATE`?**
If 43 claims name the same garage, `CREATE` would try to add 43 garages. `MERGE` adds it once and joins all 43 claims to it. With a uniqueness rule, loading twice is safe.

**Why not give claims without a broker a shared "Missing" broker?**
It would connect 3,682 unrelated claims to each other, and they would all look suspicious together. No broker means no line.
