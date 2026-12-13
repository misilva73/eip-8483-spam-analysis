# EIP-8483 spam analysis

Analytic research plan for measuring registration-spam cost, FIFO delay and migration readiness. The core approach combines deterministic queue calculations with an aggregate Glamsterdam demand and base-fee model; no transaction-level mempool simulator is planned.

- [PLAN.md](PLAN.md): the approach and steps.
- [MODEL.md](MODEL.md): the model description.
- [report/final_report.md](report/final_report.md): the final report, answering the three questions (steps 1–6).
- [report/intermediate_report.md](report/intermediate_report.md): results of steps 1–3 (pinned inputs, scenarios, closed-form attack bounds), kept as written; the final report lists what step 4 revised.
- [inputs/README.md](inputs/README.md): the pinned input files and their schemas.

To reproduce: `bash run_all.sh` (steps 2–6 and tests from the committed inputs), or `bash run_all.sh --all` to also regenerate the inputs from their sources. Python 3.12; see the final report's "How to reproduce" section for the external repositories that steps 1 and 4's calibration read.
