# Security Policy

## Scope

This policy covers the code, examples, documentation and automation maintained in this repository. The separate `query_automation/` project is not part of the Google ADK guide's documented scope; report vulnerabilities in that project to its maintainers through its own reporting process.

## Supported versions

This repository is an actively maintained example and reference project. Security fixes are made against the latest state of the default branch (`master`). There are currently no published release artifacts or older release branches with a separate support commitment.

## Reporting a vulnerability

Please do not report suspected vulnerabilities in a public issue or pull request.

1. If GitHub's **Private vulnerability reporting** feature is enabled for this repository, use it to send a report privately.
2. If private vulnerability reporting is unavailable, contact the repository maintainer through their GitHub profile and request a private channel for the report. Do not include exploit details in a public message.
3. Include the affected file or component, the potential impact, steps to reproduce, and any relevant version or commit information. A minimal proof of concept is helpful when it can be shared safely.

Please allow the maintainer a reasonable opportunity to investigate and coordinate a fix before making the issue public. Do not access, modify, or exfiltrate data that does not belong to you while validating a report.

## Response expectations

The project is maintained on a best-effort basis. Acknowledgement, investigation, remediation and disclosure timelines are not guaranteed. Reports will be assessed for impact and reproducibility, and fixes or mitigations will be documented when appropriate.

## Secrets and example credentials

Never include real API keys, access tokens, private keys, credentials, customer data or other secrets in issues, pull requests, notebooks, fixtures or example output. If a credential is exposed, revoke or rotate it immediately and report the exposure privately.
