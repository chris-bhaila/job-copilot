// Static demo: always shows mock.json, never calls the API, and switches Analyze off.
const DEMO_MODE = false;
const GITHUB_URL = 'https://github.com/chris-bhaila/job-copilot'; // linked from the static demo's "Run it yourself" block
const DEMO_TOOLTIP = 'Analyze is off in this static demo. Run the project yourself to analyze your own job descriptions.';
const BUILD_COMMAND = 'podman build -t job-copilot .';
const RUN_COMMAND = 'podman run --rm -p 7860:7860 --env-file .env job-copilot';

// Set to true once the backend has POST /api/analyze-upload.
const UPLOAD_ENABLED = false;

const MAX_PDF_BYTES = 2 * 1024 * 1024;
const FILE_TOO_LARGE = 'That file is larger than 2 MB. Choose a smaller PDF.';
const NOT_A_PDF = 'That file is not a PDF. Choose a PDF file.';
const SCANNED_PDF = 'No text could be read from that PDF. This looks like a scanned PDF, try pasting the text instead.';

const MIN_CHARS = 20; // matches the backend's min_length on jd_text
const MOCK_DELAY_MS = 1500;

const LOADING_TEXT = 'Usually under a minute. On the free tier it can take several minutes if a rate limit kicks in.';
const BUSY_MESSAGE = 'The service is busy. Try again in a few minutes.';

const EXAMPLE_JD = `We are looking for a skilled Data Engineer / AI-ML Engineer with hands-on experience in data processing, machine learning, and AI-driven solutions. The ideal candidate should be comfortable working with large datasets, developing ETL/ELT pipelines, building machine learning models, and implementing AI-powered applications using Large Language Models (LLMs).

Key Responsibilities

    Design, develop, and maintain ETL/ELT data pipelines using Python and PySpark.
    Perform data cleaning, preprocessing, exploratory data analysis (EDA), and reporting.
    Develop and implement machine learning models for prediction, classification, clustering, and forecasting.
    Work on NLP applications, including sentiment analysis and chatbot development.
    Develop Generative AI applications using LLMs, RAG architectures, embeddings, and vector databases.
    Build and optimize data integration workflows to ensure data quality, consistency, and reliability.
    Work with databases and data warehousing solutions to manage and process structured data.
    Evaluate, optimize, and deploy machine learning models and AI-based solutions.
    Collaborate with technical teams to develop scalable, data-driven applications.

Required Technical Skills

    Programming: Python, SQL, C/C++.
    Data Engineering: PySpark, ETL/ELT Pipelines, JDBC, Data Warehousing.
    Machine Learning: Scikit-learn, TensorFlow, PyTorch, MLflow.
    Generative AI: LLMs, RAG, Embeddings, FAISS, Pinecone, ChromaDB.
    NLP: NLTK, spaCy, Gensim, BERT.
    Data Analysis: Pandas, NumPy, Matplotlib, Seaborn.
    Databases: MySQL, ClickHouse.

Qualifications

    Bachelor's degree in Computer Engineering, Computer Science, or a related field.
    Practical experience in Data Engineering, Machine Learning, or AI development.
    Understanding of data pipelines, machine learning algorithms, and AI architectures.
    Ability to develop practical solutions to real-world data and AI problems.

Preferred Experience

    Experience developing RAG-based document question-answering systems.
    Experience building NLP-based chatbots and AI-powered applications.
    Knowledge of model evaluation, pipeline optimization, and data validation.
    Experience working with cloud-based data infrastructure and model deployment.

Additional Advantage

    Experience working on end-to-end AI/ML projects.
    Ability to communicate technical concepts and collaborate with cross-functional teams.


`;

// ?mock=1 uses mock.json and no parameter calls the API.
// The error values below fake a failed response, so each message can be checked.
const mockMode = new URLSearchParams(window.location.search).get('mock');

const MOCK_ERRORS = {
  error429: { status: 429 },
  error413: { status: 413 },
  error415: { status: 415 },
  errorscan: { status: 422, detail: 'no_extractable_text' },
};

// The demo resume uses the JSON endpoint; your own resume is sent as multipart form data.
function sendRequest({ jdText, source, file, resumeText }) {
  if (source === 'demo') {
    return fetch('/api/analyze', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ jd_text: jdText }),
    });
  }
  const form = new FormData();
  form.append('jd_text', jdText);
  if (source === 'file') form.append('resume_file', file);
  if (source === 'text') form.append('resume_text', resumeText);
  // No Content-Type header: the browser sets it, including the multipart boundary.
  return fetch('/api/analyze-upload', { method: 'POST', body: form });
}

// In mock mode both paths return the same sample report.
async function requestAnalysis(input) {
  if (DEMO_MODE) return fetch('/mock.json'); // static demo: no delay, no API call
  if (!mockMode) return sendRequest(input);
  await new Promise((resolve) => setTimeout(resolve, MOCK_DELAY_MS));
  const error = MOCK_ERRORS[mockMode];
  if (error) return new Response(JSON.stringify({ detail: error.detail }), { status: error.status });
  return fetch('/mock.json');
}

// Turn a failed response into a sentence. The server's text is never shown to the user.
async function messageForError(response) {
  const { status } = response;
  if (status === 429 || status >= 500) return BUSY_MESSAGE;
  if (status === 413) return FILE_TOO_LARGE;
  if (status === 415) return NOT_A_PDF;
  if (status === 422) {
    const body = await response.json().catch(() => ({}));
    if (body.detail === 'no_extractable_text') return SCANNED_PDF;
    return 'The server rejected that input. Check the job description and resume, then try again.';
  }
  return `The request failed (error ${status}). Reload the page and try again.`;
}

// Score formula, the same weights as the backend: must-haves count double.
const CATEGORY_WEIGHT = { must_have: 2, nice_to_have: 1 };
const LEVEL_SCORE = { strong: 1, partial: 0.5, none: 0 };

// How many score points a requirement costs. Bigger means a bigger gap.
function pointsLost(match) {
  return CATEGORY_WEIGHT[match.category] * (1 - LEVEL_SCORE[match.match_level]);
}

// A small circle icon: filled, half filled or empty.
function icon(shapes) {
  return `<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="2">${shapes}</svg>`;
}

document.addEventListener('alpine:init', () => {
  Alpine.data('jobCopilot', () => ({
    demoMode: DEMO_MODE,
    demoTooltip: DEMO_TOOLTIP,
    githubUrl: GITHUB_URL,
    buildCommand: BUILD_COMMAND,
    runCommand: RUN_COMMAND,
    jdText: DEMO_MODE ? EXAMPLE_JD : '',
    uploadEnabled: UPLOAD_ENABLED,
    resumeSource: 'demo', // 'demo' | 'file' | 'text'
    resumeFile: null,
    resumeText: '',
    fileError: '',
    status: 'empty', // 'empty' | 'loading' | 'error' | 'results'
    report: null,
    errorMessage: '',
    copiedId: null,
    openIds: [], // which requirement rows are expanded
    showUnmatched: false, // the "none" rows stay out of the page until asked for

    // Each level has a word and an icon shape, so colour is never the only signal.
    levels: {
      strong: { label: 'Strong', icon: icon('<circle cx="8" cy="8" r="6" fill="currentColor"/>') },
      partial: { label: 'Partial', icon: icon('<circle cx="8" cy="8" r="6"/><path d="M8 2a6 6 0 0 0 0 12z" fill="currentColor"/>') },
      none: { label: 'None', icon: icon('<circle cx="8" cy="8" r="6"/>') },
    },

    // In the static demo the sample report is shown straight away.
    init() {
      if (!DEMO_MODE) return;
      this.showSample();
      // The banner can wrap onto two lines, so measure it for the sticky left panel.
      const banner = this.$refs.banner;
      new ResizeObserver(() => this.$root.style.setProperty('--banner-h', `${banner.offsetHeight}px`)).observe(banner);
    },

    async showSample() {
      this.status = 'loading';
      try {
        const response = await requestAnalysis({});
        if (!response.ok) throw new Error(`mock.json returned ${response.status}`);
        this.setReport(await response.json());
      } catch (error) {
        console.error(error);
        this.fail('The sample report could not be loaded. Reload the page and try again.');
      }
    },

    setReport(report) {
      report.matches.forEach((match, index) => (match.id = `match-${index}`));
      this.report = report;
      this.showUnmatched = false;
      this.status = 'results';
    },

    retry() {
      if (DEMO_MODE) this.showSample();
      else this.analyze();
    },

    get resumeReady() {
      if (this.resumeSource === 'file') return this.resumeFile !== null;
      if (this.resumeSource === 'text') return this.resumeText.trim() !== '';
      return true;
    },

    get canAnalyze() {
      return !DEMO_MODE && this.status !== 'loading' && this.jdText.trim().length >= MIN_CHARS && this.resumeReady;
    },

    get hint() {
      const missing = MIN_CHARS - this.jdText.trim().length;
      if (missing > 0) return `${missing} more characters needed`;
      if (this.resumeReady) return 'Ready to analyze';
      return this.resumeSource === 'file' ? 'Choose a PDF resume to continue' : 'Paste your resume text to continue';
    },

    // Check the file in the browser before anything is sent.
    chooseFile(event) {
      const file = event.target.files[0];
      this.resumeFile = null;
      this.fileError = '';
      if (!file) return;

      const isPdf = file.name.toLowerCase().endsWith('.pdf') && ['application/pdf', ''].includes(file.type);
      if (!isPdf) this.fileError = NOT_A_PDF;
      else if (file.size > MAX_PDF_BYTES) this.fileError = FILE_TOO_LARGE;
      else this.resumeFile = file;

      if (this.fileError) event.target.value = ''; // so the rejected name is not left showing
    },

    get announcement() {
      if (this.status === 'loading') return `Analyzing. ${LOADING_TEXT}`;
      if (this.status === 'results') return `Report ready. Estimated fit ${Math.round(this.report.overall_fit_score)} out of 100.`;
      return '';
    },

    // One sentence that gives the takeaway on the must-haves.
    get mustHaveSummary() {
      const must = this.report.matches.filter((match) => match.category === 'must_have');
      if (must.length === 0) return 'No must-have requirements were found in this posting.';
      const strong = must.filter((match) => match.match_level === 'strong').length;
      const partial = must.filter((match) => match.match_level === 'partial').length;
      const noun = must.length === 1 ? 'must-have' : 'must-haves';
      const partialText = partial > 0 ? `, ${partial} partially` : '';
      return `${strong} of ${must.length} ${noun} strongly matched${partialText}.`;
    },

    // The three requirements that cost the most score points. Must-haves win ties.
    get gaps() {
      return this.report.matches
        .filter((match) => pointsLost(match) > 0)
        .sort((a, b) => pointsLost(b) - pointsLost(a) || (a.category === b.category ? 0 : a.category === 'must_have' ? -1 : 1))
        .slice(0, 3);
    },

    // Every match: must-haves first, and inside each group the biggest gaps first.
    // (Array.sort keeps the API's order when two gaps are equal.)
    get sortedMatches() {
      return ['must_have', 'nice_to_have'].flatMap((category) =>
        this.report.matches
          .filter((match) => match.category === category)
          .sort((a, b) => pointsLost(b) - pointsLost(a)),
      );
    },

    get unmatched() {
      return this.sortedMatches.filter((match) => match.match_level === 'none');
    },

    // The rows on the page. "None" rows only appear once the toggle is on.
    get groups() {
      const headings = { must_have: 'Must-have requirements', nice_to_have: 'Nice-to-have requirements' };
      const visible = this.sortedMatches.filter((match) => match.match_level !== 'none' || this.showUnmatched);
      return Object.entries(headings)
        .map(([category, heading]) => ({
          category,
          heading,
          matches: visible.filter((match) => match.category === category),
        }))
        .filter((group) => group.matches.length > 0);
    },

    count(level) {
      return this.report.matches.filter((match) => match.match_level === level).length;
    },

    get allOpen() {
      return this.openIds.length === this.groups.flatMap((group) => group.matches).length;
    },

    toggleAll() {
      const open = !this.allOpen;
      this.$root.querySelectorAll('details').forEach((row) => (row.open = open));
    },

    // Jump to a requirement from the score bar or the gaps list. A hidden "none" row is shown first.
    goTo(id) {
      if (this.report.matches.find((match) => match.id === id).match_level === 'none') this.showUnmatched = true;
      this.$nextTick(() => {
        const row = document.getElementById(id);
        row.open = true;
        row.scrollIntoView();
        row.querySelector('summary').focus({ preventScroll: true });
      });
    },

    // Runs whenever a row opens or closes, however it was triggered.
    trackOpen() {
      this.openIds = [...this.$root.querySelectorAll('details[open]')].map((row) => row.id);
    },

    loadExample() {
      this.jdText = EXAMPLE_JD;
    },

    async analyze() {
      if (!this.canAnalyze) return;
      this.status = 'loading';
      this.report = null;
      this.openIds = [];
      this.showOutput();

      try {
        const response = await requestAnalysis({
          jdText: this.jdText,
          source: this.resumeSource,
          file: this.resumeFile,
          resumeText: this.resumeText,
        });
        if (!response.ok) {
          this.fail(await messageForError(response));
          return;
        }
        this.setReport(await response.json());
        this.showOutput();
      } catch (error) {
        console.error(error);
        this.fail('Could not get a response from the server. Check your connection and try again.');
      }
    },

    fail(message) {
      this.errorMessage = message;
      this.status = 'error';
    },

    // On narrow screens the output sits below the form, so bring it into view.
    showOutput() {
      if (window.matchMedia('(min-width: 1024px)').matches) return;
      this.$nextTick(() => {
        this.$refs.output.focus({ preventScroll: true });
        this.$refs.output.scrollIntoView();
      });
    },

    // Copies text and shows "Copied" on the button with this id.
    // If the clipboard is blocked, select the text so it can be copied by hand.
    async copyText(id, text) {
      try {
        await navigator.clipboard.writeText(text);
        this.copiedId = id;
        setTimeout(() => (this.copiedId = null), 2000);
      } catch (error) {
        window.getSelection().selectAllChildren(document.querySelector(`[data-copy="${id}"]`));
      }
    },
  }));
});
