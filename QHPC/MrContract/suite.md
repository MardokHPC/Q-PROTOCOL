# suite.md — invariants of the QHPC suite

**If a value here contradicts a file, the file wins**: verify with `read`, do not trust this document.
It exists to stop reinventing the conventions, not to replace them.

---

## Folder structure

```text
<project>/
├── include/<project>/        # header-only; no CUDA header except where declared
├── src/                       # only if a TU needs nvcc or an API that must not enter the headers
├── tools/                     # CLIs; the logic lives in the .hpp, the .cpp only parse arguments
├── examples/                  # the README example, compiled and run by ctest
├── tests/                     # host-only GoogleTest
│   ├── test_<area>.cpp
│   ├── test_data_<tool>.cpp   # fixtures
│   └── device/                # suite that needs a GPU (exit 77 if none)
├── docs/                      # one file per subsystem + bench/ with raw reports
├── cmake/<project>-config.cmake.in
├── CMakeLists.txt
├── build-host.bat  build-device.bat
├── README.md  CHANGELOG.md  CONTRIBUTING.md  LICENSE
└── .github/workflows/ci.yml
```

The two `.bat` files exist for a practical reason: on Windows the build must run from a Developer
Prompt and nobody remembers it. Copy the form from another repo of the suite, change only the option
names.

## CMake

- `cmake_minimum_required(VERSION 3.18)`, `CMAKE_CXX_STANDARD 17`, `CXX_EXTENSIONS OFF`.
- Target `<project>` **INTERFACE** + alias `<project>::<project>`; `cxx_std_17` propagated.
- Options: `<PROJ>_BUILD_TESTS` **OFF**, `<PROJ>_BUILD_TOOLS` **ON**, `<PROJ>_WITH_CUDA` **OFF**.
  The host-only build is the default and the CI uses it to prove that the core does not depend on the
  toolkit.
- If a CUDA TU is needed: separate target `<project>_cuda` STATIC, linked to `CUDA::cudart`.
- Install/export: `GNUInstallDirs` + `CMakePackageConfigHelpers`, `SameMajorVersion`, so that
  `find_package(<project> CONFIG)` works on an installed tree.

## Fatal warnings

- GCC/Clang: `-Wall -Wextra -Wpedantic -Werror`. MSVC: `/W4 /WX`.
- One genex **per flag**, never `$<...:-Wall -Wextra>`: the result of a genex is not split on spaces
  and the string arrives as a malformed option.
- `.cu` through `-Xcompiler`: `-Wall,-Wextra,-Werror` **without `-Wpedantic`**. nvcc generates `#line`
  that GCC reports as an extension, and with `-Werror` every `.cu` fails.
- GoogleTest via FetchContent: include marked `SYSTEM`, otherwise `-Werror` fails for warnings not yours.

## Testing

- GoogleTest FetchContent, URL of tag `v1.15.2` (zip), `DOWNLOAD_EXTRACT_TIMESTAMP OFF`,
  `INSTALL_GTEST OFF`, `BUILD_GMOCK OFF`, `gtest_force_shared_crt ON`.
- `SKIP_RETURN_CODE 77` on every test: 77 = "this environment cannot run it" (no GPU, no device).
  Never a green that hides a test that did not run.
- `ctest --test-dir build --output-on-failure --timeout 600`.
- CLI tests verify **the exit codes**, not only the output (`run_expect.cmake` script).
- One test for every number that ends up in the README or docs, with a committed artifact to compare
  against.

## CI

Three jobs:

1. `host-only` — `<host runner: OS and versions>`, **without** the CUDA toolkit. It is the proof that
   the core is testable on a free runner: if the core grows a dependency on the toolkit, this job must
   turn red.
2. `cuda` — `<CUDA matrix: OS and toolkit versions>`. Compiles everything, runs what does not need a
   device. `-DCMAKE_CUDA_ARCHITECTURES=<arch>`. On Windows
   `NVCC_PREPEND_FLAGS=--allow-unsupported-compiler`.
3. `gpu` — **commented out**, with a note on what is missing to turn it on (exclusive self-hosted
   runner, driver, why the benchmarks are not ctest entries). A commented-out job with the explanation
   is worth more than a missing job.

Conventions: `actions/checkout@v5`, `ilammy/msvc-dev-cmd@v1` only on Windows,
`Jimver/cuda-toolkit@v0.2.36`, `concurrency` with `cancel-in-progress`, `CMAKE_BUILD_TYPE: Release`.

## API and CLI

- Gate exit codes: **0** pass/improvement, **1** regression or violated threshold, **2** verdict that
  cannot be supported (invalid comparison: different source, different schema, weights in incompatible
  units). The `2` is what separates a gate from a grep: when you cannot decide, you say so.
- Same schema in every repo. Whoever learns one tool of the suite has learned them all.
- Configuration errors are exit errors, not warnings.

## Licence, author, language

- MIT. First line: `Copyright (c) <year> <copyright holder>`.
- In README and docs use only the public handle, **never** the legal name.
- **Git identity per repo, never the global one**: `<Name> <<id>+<handle>@users.noreply.github.com>`
  (the GitHub noreply address of the account). Set it with `git config user.name` / `user.email` right
  after `git init`. A personal email must not appear in any commit: the author is public data.
- **Local documents, never published**: `MASTERHANDOFF.md`, `HANDOFF.md`, `*_REVIEW.md`, `PLAN_*.md`.
- Code, README, docs, commit messages, CHANGELOG and **every tracked document** (`AGENTS.md`
  included) are in **English**. The local contract (`MASTERHANDOFF.md`) is local and never published;
  keep it in English too. Do not mix: the file you publish is the one people read.

## README

Mandatory sections, in order:

1. badge (CI, license, release, C++17, CUDA if needed) + one sentence saying what it does;
2. **honesty on the first screen**: if the project loses against something, the table with the defeat
   inside it (the incumbent that beats it, with its number);
3. `What it is` with the table piece → command → question it answers;
4. copyable quickstart;
5. `What it is not` / `When to use it` with the incumbents;
6. `Limits` — what does not work, verified on what, and why;
7. `Quality` — number of tests, green CI jobs, sanitizers;
8. `Repository structure`.

Every number in the README is traceable to a file committed in `docs/bench/` or to a command that
reproduces it. **No number without an artifact.**

## Docs

- One file per subsystem in `docs/`, plus `docs/bench/` with the raw reports.
- `docs/` explains the *why*; the code holds only invariants, platform traps and "why it is not
  obvious". Comment density in the code: **~3% of lines**, no block over 3 lines. Prose goes in the
  docs, not in the sources.

## Process

- **Never PRs.** Never. Projects are published with direct pushes to `main`.
- Publish at the MVP, not at the idea: tag `v1.0.0` + Release with the notes, only when the CI is
  green **on the published commit**. The Release notes contain no unmeasured promises.
- Imperative, specific commits, one per logical unit; no "wip". Fixes and rethinks stay in the
  commits and in the docs: that is what separates the repo from an exercise.
- SemVer + `CHANGELOG.md` in Keep a Changelog format.
- `.gitattributes` with `* text=auto eol=lf`; `.gitignore` for `build*/`.
- A repo of the suite does not depend on another **in the library**. Only tools, bench and demos may
  use it, via FetchContent pinned to a tag. Real integration happens in a separate demo repo, not by
  merging.

## Machine

<to fill in for each project, before the first measurement: the environment every number and every
benchmark belongs to.>

- OS: `<...>`
- GPU and compute capability: `<...>`
- CUDA toolkit and driver: `<...>`
- Compiler and build system: `<...>`
- Other pinned versions: `<...>`

The same number on another environment is another number: write the environment next to the number.
