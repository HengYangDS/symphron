# Tasks

## 1. Specification

- [x] 1.1 Write the `install` capability delta under `openspec/changes/convention-from-product/specs/install/spec.md` and pass `openspec validate --all --strict`.

## 2. Convention text

- [x] 2.1 Add failing tests in `tests/test_convention.py`: the text states every restatement phrase, marker form and answer list from the conventions data; each marker form matches its pattern with an invented identifier and version; a changed conventions value changes the text; the text has no unfilled placeholder.
- [x] 2.2 Add the `[convention]` lines and marker forms to `conventions.toml` and the generator in `install/convention.py`; make the tests pass.

## 3. Install block and check

- [x] 3.1 Add failing tests: an apply with `--reply-form` writes the reply form followed by the generated convention as the block; `--check` reports matching for that block and for an output style holding it, different for a block or output style holding only the reply form, and the combined text's digests for a changed source.
- [x] 3.2 Build the block body in `install/install.py` and compare against it in `install/check.py`; make the tests pass.

## 4. Command

- [x] 4.1 Add failing tests: `symphron convention` prints the generated convention and changes nothing; the top-level usage names the command.
- [x] 4.2 Add the command and its usage line in `cli.py`; make the tests pass.

## 5. Documentation

- [x] 5.1 Replace the hand-written convention block and habits in `docs/en/guide.md` and `docs/zh/guide.md` with references to the generated text, and update the install section; add a guide test tying the case's restatement and question lines to the conventions data.
- [x] 5.2 Run the full test suite, the linter, the formatter and `openspec validate --all --strict`; all pass.
