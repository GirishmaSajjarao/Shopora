# Quality Lab Report Center

Sign in with an administrator account and open **Quality Lab > Test History**. Use the framework tabs or Folder view to navigate by framework and metric. The filter panel can narrow a folder further by dataset, evaluation type, and execution environment. Search matches report titles and IDs, models, frameworks, metrics, datasets, workflow run IDs and your tags. The newest reports appear first. The list returns one page at a time. Layout preference is saved in the current browser.

Open a report to see its configuration, execution status, and case evidence. Metadata absent from older reports stays blank. Open **Save report settings** to manage your display name, tags, favorite and archive state. To restore an archived report, open **Archived reports**, clear **Archived**, and save. These settings belong to your administrator account.

Export a single report from its preview as PDF, Excel, CSV or JSON. To export up to eight reports, select them in the list, choose a format and download a ZIP. The server caps source evidence at 4 MiB and ZIP output at 8 MiB.

Select two to four reports to compare. Score and duration changes are computed only for reports with the same framework, metric, dataset, provider, model, environment, evaluation mode, versions, case IDs and thresholds. Intentionally failing probes appear as negative controls and are excluded from the evaluated-case pass rate. Comparable score trends require a matching configuration.

The active queue above Test History retains cloud execution, cancellation and retry controls. Use **View report** on a completed job or open the GitHub Actions link when the execution stored a run ID.

Cloud jobs run on GitHub-hosted runners. With no deployment dispatch token, the scheduled worker polls hourly. A repository maintainer can dispatch the workflow immediately with the queued job ID. The Report Center still shows the job state and links the published report when ready.

Legacy records with incomplete metadata keep their original execution evidence. Layout preference is per browser. Report labels, tags, favorites and archive state follow the administrator account.

Job completion and evaluation outcome have separate columns and summary counters. A completed framework job can contain failed cases. Legacy reports retain an unrecorded job state when no job exists. Queued hosted jobs with a previous attempt count as pending retries.
