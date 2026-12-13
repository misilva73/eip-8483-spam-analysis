# EIP-8483 spam analysis

Analytic research plan for measuring registration-spam cost, FIFO delay and migration readiness. The core approach combines deterministic queue calculations with an aggregate Glamsterdam demand and base-fee model; no transaction-level mempool simulator is planned.

- [PLAN.md](PLAN.md): the approach and steps.
- [MODEL.md](MODEL.md): the model description.
- [report/intermediate_report.md](report/intermediate_report.md): results of steps 1–3 (pinned inputs, scenarios, closed-form attack bounds).
- [inputs/README.md](inputs/README.md): the pinned input files and their schemas.

To reproduce: `bash run_all.sh` (steps 2–3 and tests from the committed inputs), or `bash run_all.sh --all` to also regenerate the inputs from their sources. Python 3.12; see the report's "How to reproduce" section for the external repositories step 1 reads.
