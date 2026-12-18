# headerdiff

Compare saved HTTP response headers before and after a deploy. No requests,
ruleset or scanner; just a local diff.

```console
$ python headerdiff.py before.http after.http --values
changed cache-control: ["private"] -> ["public"]
```

One header block per file, up to 256 KiB. The HTTP status line is optional.
An empty line ends the block. Header names are case-insensitive; repeated
values keep their order. Values are compared as text, not as directives.

By default the output contains names and counts, not values. `--values`
prints only selected configuration headers, not cookies or other
unlisted values. Header names can still be sensitive; review any output
before sharing. Use synthetic captures in the repository.

Add `--json` for CI. Exit status: `0` unchanged, `1` different, `2` invalid input.

Python 3.10+. Run `python -m unittest -v` or install the command with
`python -m pip install .`.
