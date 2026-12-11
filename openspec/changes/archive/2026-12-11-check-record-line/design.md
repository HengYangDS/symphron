## Context

`install --check` builds one state per record through `record status`'s own computation: the item
counts, the expiry, the body's declared and current hashes, and `fault`, which is `None` when the
body reads. The command prints one line per record from that state.

## Goals / Non-Goals

**Goals**

- A person who runs the check reads a healthy record's item count, expiry and body hash.

**Non-Goals**

- The check's state, the plan, the apply, the entries, and the fault's own text.

## Decisions

1. **The line asks whether a fault is there, not whether the field is.** The state keeps one shape
   for every record, so the printer tests the value (`record.get("fault")`), not the key. The
   alternative — leaving `fault` out of a healthy record — would make two shapes for one state and
   push the same test into every other reader.

## Risks / Trade-offs

- A reader that relied on the key's presence to tell a healthy record from a faulted one must test
  its value instead; this repository's only such reader is the printer this Change corrects.

## Migration

None: the next run of the check prints the corrected line.
