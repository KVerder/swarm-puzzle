# Multi-hop development check

At [5b01e0e](https://github.com/KVerder/swarm-puzzle/commit/5b01e0e3c551d8fd411c6125ae2f04c48b864698) we changed the address label to “via relay” and explained how an intermediate player can pass a card on. No routes are computed for the player. This revision kept the same physical choices as the [earlier display](../decision-evidence/README.md). The [benchmark](widths.json) again selected one slot, with 96/96 repeats and 0.561 decisions per second. Two and four slots matched only 30 and 29 of 48 reference choices. All 789 tests passed with two multiprocessing warnings in a legacy rendering test.

## A complete game

[Observed decisions and independent checks](via14.json) on the same public opening at seed 513, first cell, 24 simultaneous rounds, 14 Gemma 4 12B contexts, one inference slot. Each player still has the choice to send nothing. The change altered work as well as communication.

* All 14 players forwarded. Of 138 forwards, 65 revisited a previous custodian and 11 concerned already open cards. Of 127 decisions with a pending card for a loose piece and no adjacent addressee for such cards, 79 forwarded a pending card. The earlier controller did this in only 3/280 decisions.
* All 11 initially adjacent, 19/28 two-hop and 1/3 three-hop records opened. This gave 27 pieces a decision where a holder could actually see new measurements, up from 11. The only piece request was feasible but expired. No pieces changed hands.
* 21/42 attached, down from 24. Of 230 snap proposals, 30 selected true matches. The referee settled 57 conflicting proposals first, including nine correct matches. Of 173 actual tests, 152 failed. No incorrect pair attached. Fifteen of 36 distinct failed source pieces later attached as sources.
* Seven attempted repeat inspections, three known failed pairs and three pairs scoring below 800 account for all 13 invalid decisions. Among 92 completed inspections, 25 scores were at least 800, but only two of those were siblings. One of the two true pairs was subsequently tested by the inspector. No inspection threshold guarantees a match.
* On those same 230 pre-arbitration views a first-overlap policy would have proposed 15 true pairs, uniform legal snaps two, a distance heuristic 32 and a policy counting competing overlaps 51. Separating likely matches in a long table remains difficult. Communication alone does not repair this.

## Follow-up on public decisions

The [public station audit](viaG.json) on seed 674 found 509/512 jointly correct actions. All 192 sends and 320 silence decisions were exact. The player selected the wrong source for the named target once each in the coarse, parallel and failed exercises. The failed pair was invalid and blocked. No private cohort was used.

Replay all four presentations of cases 3 and 7 across all eight stations, including all three mistakes. Suppress the extra relay sentence unless a card has a nonadjacent addressee. Work rose from 61/64 to 63/64, with one coarse mismatch and no invalid choices. All 64 packet decisions stayed correct. These are selected development cases. Independent screening must use a new deployment commitment.

The SHA-256 digest of the 64-response diagnostic is `06586e3ab38af58a7f012e323c63173939d9f02708404b0c1ee1a8de86175598`.
