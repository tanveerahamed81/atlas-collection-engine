# Route contradiction groups — v0.12.0

## The defect and its effect

Atlas retained duplicate route observations, but compared each new prefix row only with the first row. Its next-hop check also stopped at the first matching identity. With three observations, those comparisons could leave a member of a contradictory group unflagged.

The following authored input is a reproducible counterexample. It is a synthetic test fixture, not output captured from a device:

```text
O 198.51.100.0/24 [110/20] via 192.0.2.1, Gi0/1
O 198.51.100.0/24 [110/20] via 192.0.2.1, Gi0/1
O 198.51.100.0/24 [110/30] via 192.0.2.1, Gi0/1
```

| Metric order | Previous conflict flags | v0.12 conflict flags |
|---|---|---|
| 20, 20, 30 | true, false, true | true, true, true |
| 20, 30, 20 | true, true, false | true, true, true |
| 30, 20, 20 | true, true, true | true, true, true |

The same defect affected repeated next-hop identities within one route. A later contradictory observation must also qualify the earlier equal observations. Otherwise an operator or downstream reader can select an apparently unconflicted member merely because the input order changed. The [regression tests](../tests/test_route_groups.py) preserve these cases for default, BLUE and literally named `default` VRF contexts.

The inspection view had a second gap. It displayed whether a route row had been parsed, but did not display its recorded duplicate/conflict flags. A syntactically complete row could therefore appear as `Supported row parsed` without its contradictory evidence. The view now shows prefix conflicts and next-hop metric/distance conflicts. Parsing completeness remains a separate property.

## Exact original Atlas policy

These are Atlas interpretation rules. They do not claim that the recovered appliance uses the same data model or conflict policy.

**Prefix group:** all retained rows with the same normalized prefix within one invocation of the command-bound parser. Its existing signature includes protocol code/detail, candidate-default flag and the ordered list of retained path kinds, addresses, interfaces, administrative distances, metrics and next-hop VRFs. Age text remains evidence, but does not define a contradiction under this policy. The signature is not a proof of equivalent forwarding; changing ECMP order can still produce a conservative conflicting observation.

**Next-hop group:** retained paths in one route with equal kind, address, normalized interface and next-hop VRF. Differences in observed administrative distance or metric make the group contradictory. An identical IP in another interface or next-hop VRF does not belong to that same group.

Once a retained group contains a contradiction, every earlier and later member is flagged. All original observations, order, raw lines, source spans and numeric values remain available. There is no selected winner. Equal repetitions remain duplicates without a conflict flag.

Group state belongs to one parser invocation. Default and named-VRF commands cannot share it. Existing command attribution, routing-context fences and refusal of unsupported output remain active. The repair adds no commands, SSH targets, inferred routes or topology edges.

## Bounds and saved results

The prefix registry stores references to at most the existing 4,096 retained rows. It marks earlier members only when the first contradiction appears, then flags later members as they arrive. The next-hop comparison inspects at most 63 earlier paths under the existing 64-path limit.

A path beyond that limit is omitted and makes the result partial. An unparsed, omitted path cannot establish a new conflict. This differs from a retained contradiction hidden only by the HTML preview: flags from the complete retained group must survive preview truncation. The test with 100 equal prefix rows followed by a different metric checks that all 100 visible rows retain the conflict.

The inspector shows at most eight paths per displayed route. Its row-quality summary also checks the retained path list, so a recorded conflict after the first eight is visible even when that path is not individually displayed. Historical reports are displayed as recorded; the inspector does not rerun the parser or invent absent group flags.

The [publication regression](../tests/test_route_group_delivery.py) drives synthetic default and named-route contradictions through the real collector, raw capture storage, report sealing, verification, explanation and resume. It checks that the result is partial, the captures retain their hashes and command identity, and reopening the sealed result creates no new session or changed evidence.

## What the checks establish

The private before/after probe enumerates 648 finite cases: every metric tuple of length three or four from `{20, 30, 40}`, for prefix and next-hop groups in three command contexts. The independent oracle asks whether all retained members are marked when the tuple contains more than one distinct metric. Before the repair, 252 passed and 396 failed. After the parser repair, all 648 passed. These are case counts, not unittest method counts or appliance path coverage.

Fifteen new unittest methods cover ordering, equal repetitions, protocol and distance differences, interleaving, next-hop VRF separation, command isolation, age preservation, the path limit, preview truncation, display projection and saved-result delivery. The [release validation](VALIDATION-0.12.0.md) records the executed local and hosted results and the exact tested revision.

Recovered appliance source is not executed by these tests. The deeper [route application study](reconstruction-route-application-v0.12.0.md) examines a different implementation and keeps its source-derived consequences separate from this observed Atlas failure and repair.
