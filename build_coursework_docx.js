const fs = require("fs");
const { Document, Packer, Paragraph, TextRun, AlignmentType, HeadingLevel,
        LevelFormat, ExternalHyperlink } = require("docx");

const FONT = "Arial";
// helpers
const H1 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_1, children: [new TextRun(t)] });
const H2 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun(t)] });
const P  = (t) => new Paragraph({ alignment: AlignmentType.JUSTIFIED, spacing: { after: 160, line: 300 },
                                  children: [new TextRun(t)] });
// paragraph that starts with a bold label
const PL = (label, rest) => new Paragraph({ alignment: AlignmentType.JUSTIFIED, spacing: { after: 140, line: 300 },
  children: [ new TextRun({ text: label, bold: true }), new TextRun(rest) ] });
const REF = (t) => new Paragraph({ alignment: AlignmentType.JUSTIFIED, spacing: { after: 120, line: 276 },
  indent: { left: 360, hanging: 360 }, children: [new TextRun(t)] });
const center = (t, opts={}) => new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: opts.after||80 },
  children: [new TextRun({ text: t, bold: !!opts.bold, size: opts.size||22 })] });

const children = [];

// ---- Cover / template header ----
children.push(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 40 },
  children: [new TextRun({ text: "ESGCI – DBA", bold: true, size: 26 })] }));
children.push(center("Coursework – Research Topic and Literature Review", { bold: true, size: 24, after: 40 }));
children.push(center("Student: Aniket Bhattacharyya", { size: 22, after: 240 }));

// =====================================================================
// PART A
// =====================================================================
children.push(H1("Part A – Research Proposal (30 marks)"));

children.push(PL("Research Topic (Title): ",
  "Democratising Football Talent Identification and Player Development: A Generative-AI and Natural-Language-Processing Framework for Analysing Match Commentary and Video in Grassroots Indian Football."));

children.push(PL("Background of the Study. ",
  "Elite clubs increasingly use data analytics and machine learning to value players and guide recruitment (Decroos et al., 2019; Rein & Memmert, 2016). Yet these systems rely on expensive proprietary tracking data that grassroots academies in developing football nations cannot access, and established talent-identification models remain contested and biased against late developers (Vaeyens et al., 2008)."));

children.push(PL("Significance of the Study. ",
  "This study offers a low-cost, transparent alternative that extracts talent signals from freely available commentary and audio, widening access to analytics. It contributes to multimodal talent-identification theory, to practice for academies and federations, and to societal equity by broadening opportunity in under-resourced regions."));

children.push(PL("Purpose of the Study. ",
  "The purpose is to design and empirically evaluate an AI system that analyses football commentary and video transcripts to identify talent, generate individualised development plans, and validate its outputs against real player-progression outcomes."));

children.push(PL("Research Questions. ",
  "RQ1: To what extent can NLP of match commentary produce role-specific assessments that align with expert selection outcomes? RQ2: How effectively can generative AI translate detected weaknesses into actionable development recommendations? RQ3: Can commentary-derived scoring reproduce real match and penalty-shootout outcomes? Hypothesis: commentary-derived ratings correlate positively with players’ subsequent honours and national call-ups."));

children.push(PL("Research Objectives. ",
  "(1) Build an NLP pipeline detecting players and role-specific attributes from commentary; (2) develop a transparent, role-weighted shortlisting model; (3) integrate Whisper transcription of match video as a low-cost alternative to frame analysis; (4) generate LLM development plans grounded in cross-continental coaching knowledge; and (5) validate outputs by back-testing against documented outcomes using precision and correlation metrics."));

children.push(PL("Relevance of the Chosen Research Design. ",
  "A mixed-methods, design-science approach suits the study: a qualitative element interprets commentary language, while a quantitative element back-tests predictions against documented outcomes such as national call-ups and shoot-out results. This aligns with the exploratory-yet-testable questions and with scalable textual and audio data."));

// =====================================================================
// PART B
// =====================================================================
children.push(new Paragraph({ pageBreakBefore: true, heading: HeadingLevel.HEADING_1,
  children: [new TextRun("Part B – Literature Review (70 marks)")] }));

children.push(P("This review synthesises literature at the intersection of four fields relevant to the proposed study: (a) data analytics and artificial intelligence (AI) in football; (b) talent identification and development; (c) natural-language processing (NLP) and large language models (LLMs) for sports text; and (d) computer vision for match video. Keywords guiding the search included “football/soccer analytics”, “talent identification”, “player valuation”, “sentiment analysis”, “commentary event extraction”, “large language models” and “pose estimation”. Studies from the past decade were prioritised, drawn from Scopus, IEEE Xplore, SpringerLink and Google Scholar. The review is organised thematically and concludes by positioning the proposed study within the identified gaps."));

children.push(H2("Data Analytics and Artificial Intelligence in Football"));
children.push(P("The application of data science to football has matured rapidly. Rein and Memmert (2016) argued that “big data” and tactical analysis were reshaping elite performance analysis, while cautioning that data volume alone does not yield insight without sound theoretical framing. Sarmento et al. (2018), in a systematic review of match-analysis research, confirmed a surge of interest but noted fragmentation across metrics and a lack of standardisation. A landmark contribution is the Valuing Actions by Estimating Probabilities (VAEP) framework of Decroos, Bransen, Van Haaren and Davis (2019), which values every on-ball action by its probability of influencing goals, transforming a subjective judgement into an objective prediction task. Such approaches, however, depend on granular event streams such as the public Wyscout dataset released by Pappalardo et al. (2019). Beal, Norman and Ramchurn (2019) surveyed AI across team sports and identified prediction, recommendation and strategy as growth areas, while Herold et al. (2019) reviewed machine learning for attacking play and concluded that models frequently lack contextual and tactical validity. The rise of expected-goals (xG) metrics further illustrates both the appeal and the contested reproducibility of such models, since independent implementations can diverge substantially and are seldom transparent. Collectively, this body of work demonstrates the power of data-driven valuation, yet reveals a persistent dependency on costly, proprietary tracking infrastructure – an accessibility gap that is especially acute in emerging football nations."));

children.push(H2("Talent Identification and Development"));
children.push(P("Talent-identification (TID) research offers a critical counterpoint. Williams and Reilly (2000) established that soccer talent is multidimensional – physical, technical, tactical and psychological – and difficult to predict from any single measure. Vaeyens, Lenoir, Williams and Philippaerts (2008) reviewed TID programmes and concluded that traditional cross-sectional models risk excluding late-maturing “promising” players and rarely validate their own predictive success. More recently, Bergkamp et al. (2019) critiqued methodological weaknesses in TID studies, including small samples, inconsistent criteria and neglect of measurement error. The well-documented relative age effect, whereby children born early in the selection year are systematically over-represented in academies, exemplifies how selection systems can entrench structural bias. A recurring debate concerns objectivity versus expertise: data-driven scouting promises consistency and scalability, yet analysts warn that reducing players to statistics can strip away context and reinforce existing biases. This literature underscores that any AI scouting tool must be transparent, multidimensional and validated against longitudinal outcomes rather than presented as a black box – principles that directly shape the present study."));

children.push(H2("Natural-Language Processing, Sentiment Analysis and LLMs for Sports Text"));
children.push(P("Textual match data – commentary, reports and transcripts – remain comparatively under-exploited. Foundational NLP advances such as BERT (Devlin, Chang, Lee & Toutanova, 2019) enabled deep contextual language understanding, while rule-based sentiment tools such as VADER (Hutto & Gilbert, 2014) offer lightweight, interpretable alternatives well suited to resource-constrained settings. Applied to sport, Miraoui (2023) demonstrated that NLP techniques – named-entity recognition and dependency parsing – can automatically recognise events and extract insights from live commentary, identifying dominant actions through root verbs and their objects. The emergence of LLMs has accelerated this line of work: Cook and Karakuş (2024) fine-tuned open-source LLMs to generate accurate football commentary from event data on consumer-grade hardware, evidencing that domain adaptation is feasible without prohibitive resources. Complementing this, speech-recognition systems such as Whisper (Radford et al., 2023) make it possible to transcribe multilingual match audio into analysable text. Crucially for the Indian context, multilingual and code-switched commentary spanning Hindi, Bengali, Tamil and English poses additional challenges that mainstream English-centric models rarely address, strengthening the case for translation-capable transcription. This theme shows growing interest in language as a data source, yet existing work concentrates on commentary generation and event spotting rather than using commentary as a signal for talent evaluation or player development – an important gap the proposed study addresses."));

children.push(H2("Computer Vision and Multimodal Analysis"));
children.push(P("Vision-based analysis provides the richest but most resource-intensive data. Manafifard, Ebadi and Abrishami Moghaddam (2017) surveyed player-tracking methods, detailing the challenges of occlusion and camera motion. Giancola, Amine, Dghaily and Ghanem (2018) introduced SoccerNet, a large-scale dataset for action spotting that catalysed video-based event detection, and pose-estimation frameworks such as OpenPose (Cao et al., 2021) allow fine-grained biomechanical assessment. Recent multimodal systems that fuse tracking, event and contextual data point toward richer player models, but their data and compute requirements remain out of reach for most grassroots settings. Full-frame video pipelines likewise demand substantial computation and annotated footage, limiting their feasibility at grassroots level. This constraint motivates lightweight, multimodal designs in which inexpensive audio transcription substitutes for costly frame analysis, while optional vision cues enrich the model where resources permit."));

children.push(H2("Synthesis and Research Gap"));
children.push(P("Across these themes, three gaps emerge. First, high-performing analytics rely on expensive proprietary data, marginalising grassroots and Global-South contexts. Second, TID research calls for transparent, multidimensional and longitudinally validated methods, yet few AI tools satisfy these criteria. Third, although NLP and LLMs are increasingly applied to football text, commentary has not been leveraged as an accessible signal for scouting and player development. The proposed study integrates NLP-based commentary analysis, optional Whisper video transcription and LLM-generated development guidance into a single, transparent and low-cost framework, validated against documented Indian-football outcomes such as Indian Super League “Emerging Player” winners and Indian Arrows graduates who progressed to national representation. Methodologically, the study also contributes a reproducible back-testing protocol that treats subsequent honours and national call-ups as ground truth, directly responding to repeated calls in the talent-identification literature for predictive validation rather than cross-sectional description. In doing so, it sits at the convergence of these literatures and contributes an affordable, evidence-based pathway to democratising talent identification and player development."));

// ---- References ----
children.push(H2("References"));
const refs = [
"Beal, R., Norman, T. J., & Ramchurn, S. D. (2019). Artificial intelligence for team sports: A survey. The Knowledge Engineering Review, 34, e28.",
"Bergkamp, T. L. G., Niessen, A. S. M., den Hartigh, R. J. R., Frencken, W. G. P., & Meijer, R. R. (2019). Methodological issues in soccer talent identification research. Sports Medicine, 49(9), 1317–1335.",
"Cao, Z., Hidalgo, G., Simon, T., Wei, S.-E., & Sheikh, Y. (2021). OpenPose: Realtime multi-person 2D pose estimation using part affinity fields. IEEE Transactions on Pattern Analysis and Machine Intelligence, 43(1), 172–186.",
"Cook, A., & Karakuş, O. (2024). LLM-Commentator: Novel fine-tuning strategies of large language models for automatic commentary generation using football event data. Knowledge-Based Systems, 300, 112219.",
"Decroos, T., Bransen, L., Van Haaren, J., & Davis, J. (2019). Actions speak louder than goals: Valuing player actions in soccer. In Proceedings of the 25th ACM SIGKDD International Conference on Knowledge Discovery & Data Mining (pp. 1851–1861).",
"Devlin, J., Chang, M.-W., Lee, K., & Toutanova, K. (2019). BERT: Pre-training of deep bidirectional transformers for language understanding. In Proceedings of NAACL-HLT 2019 (pp. 4171–4186).",
"Giancola, S., Amine, M., Dghaily, T., & Ghanem, B. (2018). SoccerNet: A scalable dataset for action spotting in soccer videos. In Proceedings of the IEEE/CVF CVPR Workshops (pp. 1711–1721).",
"Herold, M., Goes, F., Nopp, S., Bauer, P., Thompson, C., & Meyer, T. (2019). Machine learning in men’s professional football: Current applications and future directions for improving attacking play. International Journal of Sports Science & Coaching, 14(6), 798–817.",
"Hutto, C. J., & Gilbert, E. (2014). VADER: A parsimonious rule-based model for sentiment analysis of social media text. In Proceedings of the International AAAI Conference on Web and Social Media, 8(1), 216–225.",
"Manafifard, M., Ebadi, H., & Abrishami Moghaddam, H. (2017). A survey on player tracking in soccer videos. Computer Vision and Image Understanding, 159, 19–46.",
"Miraoui, Y. (2023). Analyzing sports commentary in order to automatically recognize events and extract insights. arXiv preprint arXiv:2307.10303.",
"Pappalardo, L., Cintia, P., Rossi, A., Massucco, E., Ferragina, P., Pedreschi, D., & Giannotti, F. (2019). A public data set of spatio-temporal match events in soccer competitions. Scientific Data, 6, 236.",
"Radford, A., Kim, J. W., Xu, T., Brockman, G., McLeavey, C., & Sutskever, I. (2023). Robust speech recognition via large-scale weak supervision. In Proceedings of the 40th International Conference on Machine Learning (pp. 28492–28518).",
"Rein, R., & Memmert, D. (2016). Big data and tactical analysis in elite soccer: Future challenges and opportunities for sports science. SpringerPlus, 5, 1410.",
"Sarmento, H., Clemente, F. M., Araújo, D., Davids, K., McRobert, A., & Figueiredo, A. (2018). What performance analysts need to know about research trends in association football (2012–2016): A systematic review. Sports Medicine, 48(3), 799–836.",
"Vaeyens, R., Lenoir, M., Williams, A. M., & Philippaerts, R. M. (2008). Talent identification and development programmes in sport: Current models and future directions. Sports Medicine, 38(9), 703–714.",
"Williams, A. M., & Reilly, T. (2000). Talent identification and development in soccer. Journal of Sports Sciences, 18(9), 657–667.",
];
refs.forEach(r => children.push(REF(r)));

const doc = new Document({
  styles: {
    default: { document: { run: { font: FONT, size: 22 } } },
    paragraphStyles: [
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { size: 30, bold: true, font: FONT, color: "1F3864" },
        paragraph: { spacing: { before: 240, after: 160 }, outlineLevel: 0 } },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { size: 25, bold: true, font: FONT, color: "2E4B7A" },
        paragraph: { spacing: { before: 200, after: 100 }, outlineLevel: 1 } },
    ],
  },
  sections: [{
    properties: { page: { size: { width: 12240, height: 15840 },
      margin: { top: 1440, right: 1440, bottom: 1440, left: 1440 } } },
    children,
  }],
});

Packer.toBuffer(doc).then(b => { fs.writeFileSync("Coursework_Research_Proposal_and_Literature_Review.docx", b);
  console.log("written", b.length, "bytes"); });
