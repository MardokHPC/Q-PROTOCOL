# STATE — {{PROJECT}}

> **Single source of the numbers.** A number that is not here is not quoted. If another document
> says something different, this one wins. A number without **date + source + configuration** is
> not a number: it is a memory.

Version: **{{VERSION}}**
Last update: {{DATE}}

## Identity (what identifies this version)

| what | value |
|---|---|
| version | **{{VERSION}}** |
| branch / commit | `{{BRANCH}}` / <to fill in> |
| artifact | <binary, image, package: name and id> |
| environment | <the versions that actually matter, with the pin> |
| scope | <what is inside and what is outside> |

## What is measured

| what | value | date | machine | how | where the raw data is |
|---|---|---|---|---|---|
| <to fill in> | | | | | |

Rules for the table:

- **every row has a date and a machine**: the same number on another machine is another number;
- if the value is a ratio, state **against what** (same memory, same tokens, same batch);
- the "how" column is the protocol in three words, and "where the raw data is" points at the file.

## What is NOT approved

<!-- Here goes what looked true and is not, and what was not measured at all.
     This is the section that stops the same discussion from starting every month. -->

- <retired measurement, with the reason in one line>
- <what was not measured at all>

## How it is verified

```bash
python tools/check_memory.py
```

<project-specific commands: artifact hash, tests, environment version>
