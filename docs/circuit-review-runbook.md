# Circuit review runbook

## When to use it

The first week of every month, and after any outage that left a site with no network.

## Steps

1. **Export** the outages and the traffic of the last three full months, and add the ticket numbers and the causes.
2. **Ask** the providers for their availability reports, and run the review.
3. **The same week:** send the claims in `to-claim.csv`, the ones with the nearest date first.
4. **In the review (30 minutes):** the decisions, one owner each, and `contracts.csv` from the top.
5. **In each provider's service review:** its row in `providers.csv`, the months below the SLA and the reports that do not match.

## Verify

A path is confirmed when the provider's route map is filed, not when somebody says it on the phone. A failover is tested
when the site has worked on the backup, not when the router says it is up.

## Rollback

The review changes nothing. For a failover test, agree the window, keep the main circuit ready to be plugged back in and
tell the site before and after.

## Escalation

A tier 1 site without a real way out two reviews in a row goes to the head of IT and to whoever owns business continuity.

## What to do with each finding

| Code | Usual cause | What to do |
|---|---|---|
| CUT-OFF | One duct, one exchange or one power supply for everything | Get the cause in writing, and look for what the circuits have in common |
| ONE-CIRCUIT | The site was small when it opened | 4G or 5G first; a second line when the contract allows |
| SAME-PATH | The second provider rents the last mile from the first | Move one to another access network: another operator's fibre, radio or mobile |
| PATH-UNKNOWN | Nobody asked when it was bought | The first three questions of `provider-questions.md` |
| NOT-TESTED | It needs a window and nobody wants to touch it | Twice a year in the change calendar |
| SMALL-BACKUP | It was bought for the office of five years ago | Agree what stops on the backup, and set it in the router |
| SLA-MISSED, REPORT-DIFFERS | They count from the ticket and you from the alarm | Send times and ticket numbers, and ask for the corrected report |
| LATE-REPAIR | Nobody called at half the time | Put the hour to escalate on the contact sheet |
| REPEATED | The same weak section | Ask for the cause and another route |
| NO-TICKET | It came back by itself | Open it anyway: with no ticket there is no credit |
| NOT-CLAIMED | Each one thinks the other does it | One name, the first week of the month |
| NEARLY-FULL | Updates, cloud copies and cameras in office hours | Move them to the night before you buy more |
| QOS-DROPS | More calls than when the class was sized, or the provider rewrites the marking | Size it for the peak on both ends, and check the marking on the far side |
| NOTICE-SOON | The contract is in somebody's mailbox | Decide 90 days before, with the outages in front of you |
| OUT-OF-CONTRACT | The renewal was left for later | Ask for a price; you are in a good position to negotiate |
| CLOSED-SITE | The closing checklist did not include the lines | Cancel, or ask to move the contract to another site |
| NO-OWNER, OLD-CONTACTS | People move | Review both every quarter |
