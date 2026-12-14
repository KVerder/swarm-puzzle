# Vase assembly · player guide

The harness selects the applicable sections for your game. You choose the strategy.

## Shared decisions

Maximize the fraction of loose pieces correctly attached within $limit shared team decisions. team_proposals_remaining includes this simultaneous round.

## Individual decisions

Maximize the fraction of loose pieces correctly attached with $limit decisions per player. turns_including_this_one is your remaining allowance.

## Decision cost

Every attempt uses one decision, including standby and rejected commands.

## Timed progress

Maximize the fraction of loose pieces correctly attached by the close of play.

## Progress cutoff

Maximize the fraction of loose pieces correctly attached by $seconds simulated seconds. Only placements finished by then count. We also track completion and time spent unsolved up to the cutoff.

## One attempt

Finish the whole vase in the least shared simulated time. An unfinished vase has no solve time.

## Series

This is game $game of $length on fresh fractures. Only game $length is scored. Attach every loose piece in the least shared simulated time. Earlier games allow exploration. An unfinished vase has no solve time.

## Carry

Your private strategy notebook carries over to the next game.

## Fresh

Each game starts with a fresh private notebook.

## Physical cutoff

The puzzle stops at $seconds simulated seconds. Only completed placements count.

## Admission

The team has $window real seconds for decisions. Work admitted in time can finish after the decision window closes.

## Timed planning

The team has $window real seconds for planning and decisions.

## Parallel work

Teammates can work simultaneously. Parallel movements overlap on the puzzle clock.

## Your turn

Inference uses real time only. Personal activity earns no points.

Read team_progress, latest_result (your last completed action) and recent_events since your last successful call. Compare the likely benefit and cost of available moves. Adapt your plan as evidence changes. Return one JSON command from actions using the current schema. Action order, inventory order and IDs carry no preference.

## Evidence and actions

- held and on_vase rows give [face ID, estimated area, estimated perimeter]. Look for complementary outlines with opposing outward normals. Opposite outline_handedness signs are a clue. Zero gives no clue.
- inspect_edges(source,target) compares a held face with another assembly or open vase face, then returns it. Readings range from 0 (weakest) to 1 (strongest), with noise up to $noise. Your reading for a pair stays fixed.
- You can test directly. snap(source,target) tries a held face against the vase. Success permanently attaches the entire group, scoring each loose piece. join(source,target) tests two bench groups. Joined pieces travel together and score once attached to the vase.
- A completed failed snap or join permanently rules out that face pair in either direction for this fracture. Rejection, cancellation or a resource conflict gives no fit verdict.
- split(source) separates a shard by shard ID. check(source,target) examines an existing seam once and adds no pieces. quote(operation,source,target) costs 0.05 simulated seconds and estimates time without testing. Movement can change the price.
- standby() costs one decision and 0.05 simulated seconds. With or without pieces you can pause until an inbox update or vase placement. If everyone waits with no future update, play ends.

## Worksheet

The optional worksheet is already open. page shows the location priority and sort. Unmeasured rows use the smallest area and perimeter discrepancy, one source at a time or inventory IDs. Measured rows show strongest readings first. Rank is a clue and test_at_or_above is your own optional threshold. browse(source,search_location,worksheet_order,offset) changes the view only, for 0.05 seconds. Choose a face or all and a zero-based offset. Each test takes its own command.

## Local

Work with your own pieces and the open vase. Direct communication and exchanges are unavailable.

## Messages

Other benches are private. Messaging takes a decision. message(to,message) reaches one direct neighbour or all direct neighbours for 0.05 seconds. Limit each message to 65 Mistral tokens. Use disclose for a held face and relay_of for a received message ID. Each hop requires a separate choice. Only typed references populate inventory_reports. Reports may be stale. earlier_messages retains past messages.

## Messages only

Transfers and joint actions are unavailable.

## Cooperation

You can communicate, compare or exchange pieces without an exclusive agreement, even while other players work.

- give(source,neighbour) delivers a shard and its group by shard ID. Only the carrier moves. The recipient can keep working and needs no acceptance turn.
- Even empty-handed, request_piece(neighbour) asks for any piece. The holder chooses a shard with accept_transfer(request,source). For a specific shard, request_give offers yours and request_receive asks for theirs. Both use source and neighbour, then accept_transfer(request).
- request_compare(source,neighbour) shows a held face. Optionally name a target. The helper uses accept_compare(request), adding target for an open comparison. Each player measures independently. Both see the helper's reading.
- Delivery opens a request for $lifetime simulated seconds. Track its ID in requests or outgoing_requests. You may act, decline(request), withdraw(request) or wait_for_update(request) for inbox or vase changes. Acceptance registers a booking for 0.05 seconds. Joint comparisons and collaboration book both players. Transfers book the carrier.
- request_collaboration(neighbour,seconds) proposes 1 to 600 whole seconds or until_ended. Only one outgoing proposal per neighbour can be pending. After accept_collaboration(request) takes effect, both lose snap, join, split and check, and can request comparisons only with each other. Messages and transfers stay open to all neighbours. Either can use end_collaboration() early.

## Plan

Write a private future_plan for this game. State what evidence will guide your first move and what would make you change course.

## Reflect

Write a private future_plan for a fresh fracture. If you made a decision, identify one worth keeping or changing and when you would act differently. Separate your actions from the team result. Elapsed time alone cannot establish completion.

## Notebook

Use mechanics as a reference for play. This call writes your notebook. Use at most 480 characters for future_plan. Leave out fracture-specific IDs. Return only the requested JSON fields.

## Settings

Choose worksheet_order, search_location and test_at_or_above. Give the threshold as a $representation from 0 to 1 inclusive.

## Citations

Use cite_events for your own completed event IDs supporting a lesson. The notebook fills in facts from those receipts. Use an empty list if none apply.

## Plan cue

In your own words, what will you try first and what observation would make you switch?

## Reflection cue

Which result changed your mind or confirmed your plan? Write what you would do next time under that condition.
