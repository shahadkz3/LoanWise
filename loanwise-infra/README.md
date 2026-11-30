# LoanWise AWS infrastructure preparation

Current cleaned_v1 review: version-specific, checksum-bound bundles and strict source/context allowlists now support cleaned_v1 and explicit original rollback. Read [AWS readiness](../docs/aws_readiness.md) for fixes, local evidence, outstanding Docker checks and required decisions. No deployment occurred.

Eight numbered templates in `templates/` prepare deployment/build/runtime IAM, private storage, ECR, CloudFront, the existing Cognito design, CodeBuild, Lambda/HTTP API and monitoring. `templates/cognito.yaml` is preserved; numbered `05-cognito.yaml` is its identical copy. Deploy one Cognito template, not both.

Read [the deployment plan](../docs/aws_deployment_plan.md) for stack order, placeholders, dependency bootstrap, frozen artifact packaging, SDK isolation, commands, rollback and retained resources. No AWS resources, image publication or artifact uploads were performed.

Run from the project root:

```sh
.venv/bin/cfn-lint loanwise-infra/templates/*.yaml
.venv/bin/python loanwise-infra/scripts/validate_local.py
.venv/bin/python -m unittest discover -s loanwise-infra/tests -v
```

Docker is now available; local Linux ARM64 build, exact Python 3.14.6/native imports, inference/explanations/auth fixtures and isolated SDK container checks pass. See [container verification](../docs/container_verification.md) for pinned digest, image ID, size and local-only timing. AWS runtime/service integration remains unverified. Fourteen offline infrastructure tests and both extracted production-Cognito fixture releases pass; they do not establish Linux or AWS integration. Binary wheels were checked for the exact inference pins on Python 3.14/Linux arm64. Real AWS/Cognito/browser integration is unverified. No VPC or additional data service is needed.
