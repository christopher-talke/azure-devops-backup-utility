# Transparency

<!--@include: ../parts/beta.md-->

You should not have to trust us. Check for yourself:

| Question | Where to look |
|---|---|
| What does it depend on? | [Dependencies](./dependencies) |
| What does it ask Azure DevOps for? | [Every request, with its code](./components) |
| Are the claims true? | [Each claim, its code and its test](./claims) |
| What secrets are removed? | [Security & Redaction](./security) |
| Is personal data removed? | [No](./claims#personal-data) |
| What programs does it start? | [Every command](./dependencies#programs-it-starts) |
| What is in a release? | [Check a release](#check-a-release) |

## How the links stay correct

1. A script reads the source code and finds every Azure DevOps request, program and package.
2. The build stops if one is not listed here, or if a listed one is gone.
3. Each link goes to the exact line in the commit the page was made from.
4. Every week, a check confirms that Microsoft's pages still exist and show the same request.

People still choose which Microsoft page matches each request, and write the claims. The script cannot tell if a claim is worded well. See [the script](https://github.com/christopher-talke/azure-devops-backup-utility/tree/main/tools) and [the lists](https://github.com/christopher-talke/azure-devops-backup-utility/tree/main/transparency).

## Check a release

Each release built by our release workflow has:

- **SBOMs** (lists of everything inside) in CycloneDX format, for the tool, dashboard, website and build tools. The tool's SBOM is also inside the `.whl` file.
- **`SHA256SUMS`**, to check your download.
- **Signed proof** that GitHub built the files from this repository.

```bash
sha256sum --check SHA256SUMS
gh attestation verify ado_backup-*.whl --repo christopher-talke/azure-devops-backup-utility
unzip -p ado_backup-*.whl '*/sboms/*.json'
```

The proof shows where a file came from. It does not show that the code is safe.
