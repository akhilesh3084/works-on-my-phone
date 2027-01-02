# Works On My Phone

A user writes "the app crashes when I search". The developer tries it, and it works fine.

This tool reads the report, uses the app on a virtual Android phone, and comes back with the exact steps that make it crash.

**[See it answer a report](https://github.com/akhilesh3084/works-on-my-phone/issues/1)** that says only "I tap search, type a word and press OK, and sometimes the app closes". The tool found out that the phone has to be turned.

[![tests](https://github.com/akhilesh3084/works-on-my-phone/actions/workflows/tests.yml/badge.svg)](https://github.com/akhilesh3084/works-on-my-phone/actions/workflows/tests.yml)

**[See every bug it was tested on](https://akhilesh3084.github.io/works-on-my-phone/)**, found or not, with steps and photos.

## Results
<!-- results start -->
The final test has not run yet.
<!-- results end -->

A bug counts when at least 2 of 3 tries find the right crash. Every way had the same time, 10 minutes per try. [How the test works](docs/DESIGN.md#the-test).

## Use it in your project
When you label an issue `find-steps`, the answer appears as a reply. It runs on GitHub's own machines and costs nothing for public projects.

1. Create a free key at [aistudio.google.com/apikey](https://aistudio.google.com/apikey). Save it in your project under **Settings > Secrets and variables > Actions** with the name `GEMINI_API_KEY`.
2. Create a label with the name `find-steps`.
3. Add this file as `.github/workflows/find-steps.yml`:

```yaml
name: find steps
on:
  issues:
    types: [labeled]
permissions:
  contents: read
  issues: write
jobs:
  find-steps:
    if: github.event.label.name == 'find-steps'
    runs-on: ubuntu-latest
    timeout-minutes: 60
    steps:
      - uses: actions/checkout@v5
      - run: ./gradlew assembleDebug            # build your app, or download a release
      - uses: akhilesh3084/works-on-my-phone@v1
        with:
          app: app/build/outputs/apk/debug/app-debug.apk
          gemini-key: ${{ secrets.GEMINI_API_KEY }}
```

Only people who may add labels can start it. The phone has no accounts on it.

## Use it on your computer
You need Python 3.11 or newer, `adb`, and one running virtual phone (Android 7.1 or newer).

> **The virtual phone is wiped before every try.** The tool refuses to work with a real phone.

```
pip install git+https://github.com/akhilesh3084/works-on-my-phone
```
Put your key in a file named `.env`, in the folder where you run the command:
```
GEMINI_API_KEY=your-key
```
Write the bug report into a text file, with the title on the first line. Then:
```
works-on-my-phone find app.apk report.txt
works-on-my-phone repeat runs/latest/result.json app.apk
```
The first command looks for the steps and saves them with a photo of each one. The second performs them again.

## How it works
1. An AI turns the report into a checklist.
2. Android says what is on the screen. The AI picks the next action **from a list**, with a probability for each one.
3. Good options that were not picked are remembered. When the tool is lost, it starts clean and goes to the best one of them.
4. All steps done, but no crash? Then the report left something out. The tool repeats the path with small changes: turning the phone, leaving and coming back, odd texts.
5. A crash counts only if it fits the report and comes back from a clean start. Then the steps that are not needed are removed.

More in [docs/DESIGN.md](docs/DESIGN.md).

## What it cannot do
- Problems that are not crashes, such as a wrong colour.
- Games and maps, because Android cannot say what is drawn there.
- Apps that need a login.
- It misses bugs. The results page lists all of them.

Your report is sent to Google's Gemini. On the free plan [Google may use such texts](https://ai.google.dev/gemini-api/terms) to improve its products, so do not use it for private reports.

The idea is not new. Research tools such as [ReBL](https://arxiv.org/abs/2407.05165) do this too. This one is free, needs one file in your project, and is made for reports that leave something out.

## Work on it
```
git clone https://github.com/akhilesh3084/works-on-my-phone
cd works-on-my-phone
pip install -e ".[dev]"
pytest
```
The tests need no phone and no key.

Test bugs and most of their steps come from [Themis](https://github.com/the-themis-benchmarks/home). MIT license.
