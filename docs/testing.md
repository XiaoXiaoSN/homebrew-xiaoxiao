# Testing the tap

The **Check tap** workflow runs for every pull request, every push to `master`,
and on manual dispatch. It uses a read-only GitHub token and does not publish
packages, change branches, or merge pull requests.

## Checks

The Ubuntu job runs the offline Python updater tests and parses every Formula
and Cask with `ruby -c`.

The macOS job uses the stable Homebrew release and checks all three packages:

- `brew style` and `brew audit --strict` validate package definitions. Cask
  audits also download and inspect the pinned archives. The `livecheck_version`
  audit is excluded because a newer upstream release does not invalidate the
  pinned version; release discovery belongs to the update workflow.
- `pokesay` is installed from source, runs its `test do` block, and is uninstalled.
- `font-noto-nerd` is installed through Homebrew. CI checks all nine selected
  font files exist and confirms that uninstall removes them.
- `alt-tab-macos-free` is fetched with Homebrew's SHA-256 verification. CI checks
  ZIP integrity, the app bundle's property list, bundle ID, pinned version, and
  executable file. The app is not launched, and no macOS permissions are granted.

The AltTab fork is intentionally self-signed. CI uses the normal third-party
cask audit, without `--new`, so it does not impose the official Homebrew cask
repository's notarization requirement. It does not disable Gatekeeper or remove
quarantine attributes. A passing job is evidence of package integrity and
installation metadata, not a GUI or accessibility-permission test.

Running all packages also tests the workflow when only CI or updater files
change. The initial CI change must be merged after the accompanying `pokesay`
repair and Cask cleanup; it deliberately does not grandfather the old always-
failing `pokesay` test or outdated package definitions.

## Local checks

From this repository, the offline checks are:

```bash
python3 -m unittest discover -s tests -v
find Formula Casks -name '*.rb' -print0 | xargs -0 -n 1 ruby -c
```

For the package checks, use a disposable macOS environment with this checkout
installed as the `xiaoxiaosn/xiaoxiao` tap. Run the corresponding commands in
[the workflow](../.github/workflows/check.yml). The install checks change that
environment's installed packages and fonts.

The workflow uses Homebrew's supported
[tap setup action](https://github.com/Homebrew/actions/tree/1f8e202ffddf94def7f42f6fa3a482e821489f9c/setup-homebrew)
and the documented [`style`, `audit`, `fetch`, and `test` commands](https://docs.brew.sh/Manpage).
