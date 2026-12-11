# Validation boundaries, data transformation and feature flags

The selected source has different validation policies at different boundaries. Task validation can return transformed data or throw. The worker's artifact-contract check normally logs an invalid-data result and continues. A schema compilation or validator exception can still escape into the publication error path. These distinctions close specific unknown edges left by the v0.8 execution and publication chapters.

This chapter is a static source reconstruction. It does not execute the recovered application or assert the deployed feature flags, complete contract schema, external library versions or accepted device-output matrix. [Metadata and claim receipt](evidence/rea-validation-v0.9.0.json)

## Evidence and source-review loop

An actual REA 6.10.1 producer examined four newly selected files, totaling 11,483 bytes. All four parsed, with zero invalid UTF-8 files, skipped files or parse failures. The producer recorded 936 AST nodes and 40 static findings; findings are not a vulnerability count. The complete parent is:

`ev_164164da6f9e90bdf7fd0e55eb39218e48f196bbbb2178e8911843ccfb93bbe3`

Canonical source-module identities were selected from an exhausted 22-row reference view. Four exact module item views were retained. Module aliases and imported packages remain unresolved in the analysis graph; the documented caller composition additionally uses direct source reading. Application coverage is complete only within the four-file extracted container. Semantic coverage remains unknown, with 203 explicit unknown records.

The worker artifact caller and L2-interface validator reuse their exact v0.8 source identities and complete retained parents. They were not redundantly analyzed. Selected fresh source identities agree with archive bytes, the authoritative index and the REA source-module hashes. The complete private checkpoint retains original bodies and complete graphs; public evidence contains summaries, identities and source anchors.

An independent reviewer checked all twelve claims against the four fresh sources and two reused callers. The review corrected one meaningful overgeneralization: the flag helper uses JavaScript's `in` operator, so its generic string branch is not limited to own properties. It also tightened two descriptions: the registry returns the same data reference, which does not establish immutability, and structural schema selection does not authenticate schema origin. The corrected claims retain the exact comparisons and intended-domain limits.

## 1. Artifact contract selection and ordinary failure

The worker chooses its artifact schema from the result. AIM has priority. Otherwise, a cloud-collector marker together with `ENABLE_NEW_CLOUD_MODEL` selects the cloud schema; the remaining branch selects the device schema. It calls the shared registry without requesting throwing behavior. If the returned result is not ok, it writes a validation error to the logger and returns. The enclosing success-artifact path then proceeds to storage. This is the ordinary invalid-data branch; it is not an unconditional promise that every validation-related problem is ignored. [VAL090-C12; reused worker source, lines 377–405 and 431–455.]

The registry obtains or compiles a validator, calls it, and either returns `{ok: true, data}` or handles a false validation result. Its default `throwOnError` is false. When true, invalid data throws instead. There is no local catch around compilation or the validator invocation. Those exceptions can escape the worker's validation helper into `_publishResultOrError`'s catch, where the notification becomes an error. [VAL090-C04, C12.]

| Condition | Selected consequence |
|---|---|
| Artifact validator accepts | Return the same data reference; the worker continues. |
| Artifact validator returns invalid | Return an error result; the worker logs and continues its success-artifact storage branch. |
| Schema compilation throws | Propagate through the validation helper into the enclosing publication catch. |
| Validator invocation throws | The same exception path remains available. |
| Logging itself throws | There is no local catch in the validation helper; outer handling remains material. |

This distinction prevents two opposite errors: claiming that the schema check blocks every invalid artifact, or claiming that validation can never affect publication.

## 2. What the schema registry actually owns

The selected `SchemaRegistry` constructs Ajv2020 with `allErrors: true` and `strict: true`, followed by caller-supplied options. The later option spread can override those requested defaults. It calls `addFormats`. This reconstructs the wrapper's requested configuration; the external library implementation and missing schema bodies still determine detailed acceptance, transformation and error behavior. [VAL090-C02.]

The compiled-validator cache uses a string schema `$id`. A matching key returns the cached validator before compilation. This lookup does not compare schema-content hashes. A schema without a string `$id` does not enter that explicit wrapper cache. The underlying library may have its own behavior, which is outside this pass. These observations do not prove a deployed identifier collision or incorrect validation. [VAL090-C03.]

The shared `getSchemaRegistry()` singleton constructs its registry with no custom options and reuses it. The task-validation module creates a different registry with `removeAdditional: true`. The artifact and task paths therefore do not share one uniform validation policy. [VAL090-C05–C06.]

The module also reads `contractVersionSchema.const`, asserts that it is a valid semantic-version string and exports it. The imported JSON body was not found in the bounded search, so the literal contract version remains unknown. The existence of this assertion does not supply the missing version value. [VAL090-C01, C11.]

## 3. Task validation has three dispatch branches

The task wrapper chooses a branch by structure and in a fixed order:

| Priority | Structural test | Selected operation | Returned value |
|---|---|---|---|
| First | Non-null object with a callable `safeParse` | Call `safeParse(result)`; throw when `success === false` | Returned `data` |
| Second | Non-null object with a string `$schema` | Call the task registry with `throwOnError = true` | Registry's `data` reference |
| Otherwise | Remaining schema value | Call `schema.validate(result, joiOptions)`; throw on its error | Returned `value` |

An object exposing both `safeParse` and `$schema` takes the first branch. The structural tests do not prove that an object came from an authentic Zod or JSON Schema implementation. The selected wrapper deliberately avoids an `instanceof` test for its first branch. Imported `isNonNullable` and external validator bodies remain dependency limits. [VAL090-C07.]

The default Joi-style options request stripping unknown object properties while retaining the distinct `arrays: false` setting. A caller can replace the options argument. The JSON-schema task registry requests additional-property removal; whether a particular field is removed depends on the missing schema and library behavior. The Zod and Joi-style branches return their parsed data/value rather than unconditionally returning their input. The JSON branch's same-reference return does not mean its contents were preserved. [VAL090-C06, C08.]

For the reused L2-interface caller, `ENABLE_JSON_SCHEMA_TASK_VALIDATION` selects between imported JSON schemas and the visible Joi schema construction. That caller deduplicates mapped interfaces before whole-result validation. Its entry-validation helper also has a flag branch; when JSON-schema validation is selected, it uses the imported entry schema rather than the supplied item schema. The v0.8 source receipt preserves these caller identities. None of this establishes the absent JSON schema's required fields or complete output model.

## 4. Declared defaults and deployed values are different evidence

For a declared flag, the backend helper reads the corresponding environment variable and lowercases it without trimming. Exact `true` or `false` chooses the boolean. Other text falls back to the declared default. The defaults initialize declared flags to false, then set `ENABLE_NEW_CLOUD_MODEL` and `ENABLE_WLC_FAST_DISCOVERY` to true. In this source declaration, `ENABLE_JSON_SCHEMA_TASK_VALIDATION` remains false. Actual deployment environment values were not observed. [VAL090-C09–C10.]

| Authored environment example for a declared flag | Selected static result |
|---|---|
| `TRUE` | True after lowercasing. |
| `false` | False. |
| ` true ` | Falls back to the declared default; whitespace is not trimmed. |
| `1` | Falls back to the declared default. |
| Absent | Falls back to the declared default. |

The function also accepts a generic string. Its fallback uses `featureFlag in defaultFeatureFlags` on a normal object. Inherited-property names can therefore enter that branch. For that broader input domain, the selected source does not independently constrain the returned property to boolean. This is a static boundary observation, not evidence that normal discovery callers supply such names or that a runtime incident occurred. The corrected ledger keeps ordinary examples scoped to the declared flags.

## 5. What the bounded schema search did not find

The search examined all 16,913 indexed source paths and 19,031 archive member names for the six exact imported suffixes: version, device, cloud, AIM, L2-interface task and L2-interface entry schema JSON. No matching body was found. This establishes only that named inventory boundary. It does not prove the schemas were absent from the original appliance, another package, an embedded representation or a runtime installation. [VAL090-C11.]

Consequently, this pass does not invent the contract version, mandatory JSON fields, schema migration behavior, every validation mutation or the deployed flags. The source exposes the wrapper policy and its callers; the unavailable schema content remains a separate evidence requirement.

## Atlas consequence

Atlas's new finalization recovery is an independent protocol. It validates exact intent, report, run and artifact identities before creating missing publication files and refuses conflicting evidence. The source analysis motivates separating validation outcome, artifact existence and completion; it does not assert that the recovered application implements Atlas's protocol. Detailed behavior and executed crash cases are recorded in the v0.9 reconstruction and validation documents.

## Exact fresh source identities

All line anchors in the public receipt are inclusive and one-based. They refer to these recovered logical paths and exact hashes, not to an executed bundle offset:

| ID | Logical path | SHA-256 |
|---|---|---|
| VAL090-S01 | `packages/backend-utils/src/lib/featureFlag.ts` | `2051964a342285963e63be642259bcdb23ea6d045cfa78525126e53ed9969ccb` |
| VAL090-S02 | `packages/discovery-shared/src/lib/validation/schemaRegistry.ts` | `34ce99d5e494587fb19eb3676cdedd4797282a25924af1a6b954cb390589c0e7` |
| VAL090-S03 | `packages/discovery-shared/src/worker/configuration/tasks/validation.js` | `c38d1550b5403fb78aa54f2c3d81e82b44d8b80f428820aee383763d11024a90` |
| VAL090-S04 | `packages/utils/src/lib/featureFlag.ts` | `ad58a4e66c7c134c47f8a31c29777278112d093f454fec3deabedb4698b7f6d6` |
