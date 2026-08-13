# Google Form Tester

A lightweight Python utility for generating randomized test responses for Google
Forms that you own or have permission to test.

Google Form Tester discovers supported questions, selects synthetic answers, and
submits up to 50 responses in one session. It uses only Python's standard library,
so there are no packages, browser drivers, automation frameworks, or specific web
browsers to install.

> **Responsible use:** Only run this tool against forms you own or are explicitly
> authorized to test. Do not use generated responses as genuine survey data, to
> satisfy graded response-collection requirements, or to interfere with someone
> else's form. Synthetic data should always be identified and removed before a
> form is used for real collection or analysis.

## Why use it?

Manually entering sample responses is slow when you are building or checking a
form. This project can help you:

- test answer collection before sharing a form;
- populate a form with clearly synthetic data for charts and spreadsheet demos;
- check whether questions and answer choices were configured correctly;
- rehearse classroom presentations using a form you control;
- test linked Google Sheets, formulas, dashboards, or Apps Script workflows;
- demonstrate how different randomized answers affect summary charts;
- perform repeatable QA without clicking through the same form dozens of times.

For university work, it is suitable for testing your own form, preparing a demo,
or validating an analysis pipeline. It is not a substitute for recruiting real
participants when an assignment or research method requires genuine responses.
If a deadline or response target is unrealistic, ask the instructor whether
synthetic data is allowed and label it clearly if permission is granted.

## Features

- Interactive URL and run-count prompts
- Maximum of 50 responses per session
- Random answers for supported Google Forms questions
- Automatic HTTPS submission with no confirmation required between runs
- Random 1–3 second pause between submissions
- Up to three retries for transient network failures
- Opens the form once in the system default browser for visibility
- Optional Opera fallback when Windows cannot open the registered default browser
- Graceful Ctrl+C handling
- No external Python dependencies

## Requirements

- Python 3.9 or newer
- Internet access
- A public Google Form that accepts responses
- Ownership of, or explicit permission to test, the form

Opera is **not required**. The script works with whichever browser your operating
system has registered as the default, including Chrome, Edge, Firefox, Brave, or
Opera.

Forms requiring sign-in, CAPTCHA, or file uploads are not supported. Google may
change its public Forms page format at any time, which can affect field discovery.

## Quick start

Clone or download the repository, open PowerShell or Command Prompt in the project
folder, and run:

```bash
py main.py
```

Paste the complete Google Form URL when prompted:

```text
Enter Google Form URL: https://docs.google.com/forms/d/e/.../viewform
How many test runs? 5
```

The script then discovers the questions, opens the form once, and submits the
requested number of randomized responses automatically:

```text
[form-test] Starting session
[form-test] Found 5 automatically fillable field(s).

[form-test] Run 1/5
[form-test] Prepared 5 field(s):
  - Example question: Example answer
[form-test] Submitting automatically...
[form-test] Run completed

[form-test] Session complete: 5/5 runs.
```

Check the form's **Responses** tab or its linked Google Sheet to verify the test
entries. Delete synthetic responses before beginning real data collection.

## Supported URLs

The URL validator accepts standard links such as:

```text
https://docs.google.com/forms/d/e/FORM_ID/viewform
https://forms.gle/SHORT_ID
```

Editor URLs, non-Google links, and empty input are rejected.

## Supported questions

The tester can generate values for common public Google Forms fields, including:

- short and long text;
- multiple choice;
- checkboxes;
- dropdowns;
- dates and times;
- many grid-style questions.

Generated text is visibly synthetic. Email-like questions use `example.com`
addresses, while names and free-text answers are marked as QA test data.

Some specialized, validated, multi-page, or newly introduced question formats may
not work correctly. Always inspect the resulting responses before relying on a
test run.

## Browser behavior

Python asks the operating system to open the form in its default browser. Browser
automation is not used, so the automatic submissions continue even if the visible
tab is closed.

### Optional: using Opera on Windows

You only need these steps if you personally want Opera to be your default browser:

1. Open **Windows Settings**.
2. Go to **Apps > Default apps**.
3. Select **Opera**.
4. Set Opera as the default application for HTTP and HTTPS links.

If Windows cannot launch its registered default browser and Opera happens to be
installed, the script checks common Opera installation locations as an optional
fallback. If Opera is not installed, automatic submissions still continue; only
the informational browser tab may fail to open.

## How it works

1. The script validates and downloads the public form page.
2. It reads the question and option identifiers exposed by Google Forms.
3. It generates a randomized synthetic answer for every discovered field.
4. It submits those values to the form's standard HTTPS `formResponse` endpoint.
5. It reports progress and repeats until the requested run count is complete.

The script does not read your Google account, bypass access controls, solve
CAPTCHAs, or automate browser clicks. It cannot verify entries inside the owner's
Responses dashboard, so you should confirm them there after a test.

## Troubleshooting

### `Cannot start automatic submission`

Make sure the form is published, accepts responses, does not require sign-in, and
uses a standard `docs.google.com/forms` or `forms.gle` URL.

### No fields were discovered

The form may use unsupported question types, require authentication, or have a
page structure the current parser does not recognize.

### A submission failed

The script retries transient failures three times. Persistent failures can mean
the form was closed, the network is unavailable, validation rejected an answer,
or Google changed the submission flow.

### `py` is not recognized

Install Python from [python.org](https://www.python.org/downloads/) and enable
**Add Python to PATH** during setup. Depending on your installation, this command
may also work:

```bash
python main.py
```

## Project structure

```text
google-form-tester/
├── .gitignore
├── LICENSE
├── main.py
├── requirements.txt
└── README.md
```

`requirements.txt` intentionally contains no packages because the project uses
only the Python standard library.

## Contributing

Bug reports and focused improvements are welcome. Useful contributions include
support for additional question types, clearer diagnostics, parser fixtures, and
tests using forms specifically created for QA. Do not include private form data,
real participant responses, credentials, or authentication cookies in issues or
pull requests.

## License

Released under the [MIT License](LICENSE). You may use, copy, modify, and
distribute the project subject to the license terms.

## Disclaimer

This project is an independent testing utility and is not affiliated with or
endorsed by Google. Google Forms is a trademark of Google LLC. You are responsible
for using the tool lawfully, following institutional policies, respecting consent,
and complying with Google's terms and applicable rate limits.
