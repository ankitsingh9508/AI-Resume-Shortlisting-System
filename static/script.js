
"use strict";

/* =========================================
   RESUMEAI - SCREENING APPLICATION
========================================= */

const $ = (id) => document.getElementById(id);

const screeningForm = $("screeningForm");
const jobDescription = $("jobDescription");
const resumeFiles = $("resumeFiles");
const uploadBox = $("uploadBox");
const fileList = $("fileList");
const analyzeButton = $("analyzeButton");
const message = $("message");

const resultsSection = $("resultsSection");
const rankingList = $("rankingList");

const totalUploaded = $("totalUploaded");
const totalAnalyzed = $("totalAnalyzed");
const totalFailed = $("totalFailed");

const downloadButton = $("downloadButton");
const uploadLimitText = $("uploadLimitText");
const selectedFileCount = $("selectedFileCount");

const MAX_FILES = 10;
const MAX_FILE_SIZE = 5 * 1024 * 1024;

let selectedFiles = [];
let latestRanking = [];

/* =========================================
   MESSAGE
========================================= */

function showMessage(text, type = "") {
    if (!message) return;

    message.textContent = text;
    message.className = "message";

    if (type) {
        message.classList.add(type);
    }
}

/* =========================================
   PROFILE
========================================= */

function getInitials(name) {
    return String(name || "HR")
        .trim()
        .split(/\s+/)
        .filter(Boolean)
        .slice(0, 2)
        .map(part => part.charAt(0))
        .join("")
        .toUpperCase() || "HR";
}

async function loadHRProfile() {
    try {
        const response = await fetch("/current-user", {
            method: "GET",
            credentials: "same-origin",
            headers: {
                "Accept": "application/json"
            }
        });

        if (response.status === 401) {
            window.location.href = "/login";
            return;
        }

        if (!response.ok) {
            throw new Error("Unable to load HR profile.");
        }

        const data = await response.json();
        const user = data.user || data;

        const name = user.name || user.full_name || "HR Workspace";
        const email = user.email || "Recruitment Team";
        const initials = getInitials(name);

        if ($("sidebarName")) {
            $("sidebarName").textContent = name;
        }

        if ($("sidebarEmail")) {
            $("sidebarEmail").textContent = email;
        }

        if ($("sidebarAvatar")) {
            $("sidebarAvatar").textContent = initials;
        }

        if ($("topbarAvatar")) {
            $("topbarAvatar").textContent = initials;
        }

    } catch (error) {
        console.error("Profile error:", error);

        if ($("sidebarName")) {
            $("sidebarName").textContent = "HR Workspace";
        }

        if ($("sidebarEmail")) {
            $("sidebarEmail").textContent = "Profile unavailable";
        }
    }
}

/* =========================================
   LOGOUT
========================================= */

$("logoutBtn")?.addEventListener("click", async () => {
    const button = $("logoutBtn");

    if (button) {
        button.disabled = true;
    }

    try {
        const response = await fetch("/logout", {
            method: "POST",
            credentials: "same-origin"
        });

        if (!response.ok) {
            throw new Error("Logout failed.");
        }

        window.location.replace("/login");

    } catch (error) {
        console.error("Logout error:", error);

        if (button) {
            button.disabled = false;
        }

        showMessage("Unable to logout. Please try again.", "error");
    }
});

/* =========================================
   THEME
========================================= */

const themeToggle = $("themeToggle");

function applyTheme(theme) {
    const selectedTheme = theme === "light" ? "light" : "dark";

    document.documentElement.setAttribute(
        "data-theme",
        selectedTheme
    );

    document.body.classList.toggle(
        "light-mode",
        selectedTheme === "light"
    );

    if (themeToggle) {
        themeToggle.setAttribute(
            "aria-label",
            selectedTheme === "light"
                ? "Switch to dark mode"
                : "Switch to light mode"
        );
    }
}

let savedTheme = "dark";

try {
    savedTheme = localStorage.getItem("resumeai-theme") || "dark";
} catch (error) {
    console.warn("Theme storage unavailable.");
}

applyTheme(savedTheme);

themeToggle?.addEventListener("click", () => {
    const currentTheme =
        document.documentElement.getAttribute("data-theme") || "dark";

    const nextTheme =
        currentTheme === "dark" ? "light" : "dark";

    applyTheme(nextTheme);

    try {
        localStorage.setItem("resumeai-theme", nextTheme);
    } catch (error) {
        console.warn("Could not save theme preference.");
    }
});

/* =========================================
   MOBILE SIDEBAR
========================================= */

const sidebar = $("sidebar");
const menuButton = $("mobileMenu");
const sidebarOverlay = $("sidebarOverlay");

function closeSidebar() {
    sidebar?.classList.remove("open");
    sidebarOverlay?.classList.remove("show");
}

menuButton?.addEventListener("click", () => {
    sidebar?.classList.toggle("open");
    sidebarOverlay?.classList.toggle("show");
});

sidebarOverlay?.addEventListener("click", closeSidebar);

sidebar?.querySelectorAll(".nav-btn").forEach(link => {
    link.addEventListener("click", closeSidebar);
});

/* =========================================
   DESCRIPTION COUNTER
========================================= */

function updateDescriptionCount() {
    const counter = $("descriptionCount");

    if (!counter || !jobDescription) return;

    counter.textContent =
        `${jobDescription.value.length.toLocaleString()} / 20,000`;
}

jobDescription?.addEventListener("input", updateDescriptionCount);

/* =========================================
   FILE VALIDATION
========================================= */

function validateFile(file) {
    const extension = file.name.split(".").pop().toLowerCase();

    if (extension !== "pdf") {
        return `${file.name}: Only PDF files are supported.`;
    }

    if (file.size === 0) {
        return `${file.name}: File is empty.`;
    }

    if (file.size > MAX_FILE_SIZE) {
        return `${file.name}: Maximum file size is 5 MB.`;
    }

    return null;
}

/* =========================================
   FILE SIZE
========================================= */

function formatFileSize(bytes) {
    if (bytes < 1024 * 1024) {
        return `${(bytes / 1024).toFixed(1)} KB`;
    }

    return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

/* =========================================
   FILE LIST
========================================= */

function updateLimitText() {
    if (uploadLimitText) {
        uploadLimitText.textContent =
            `Maximum ${MAX_FILES} resumes per batch`;
    }
}

function renderFileList() {
    if (!fileList) return;

    fileList.replaceChildren();

    if (selectedFileCount) {
        selectedFileCount.textContent =
            `${selectedFiles.length} file${selectedFiles.length === 1 ? "" : "s"} selected`;
    }

    if (!selectedFiles.length) {
        const empty = document.createElement("div");

        empty.className = "empty-files";
        empty.textContent = "No resumes selected yet.";

        fileList.appendChild(empty);
        return;
    }

    selectedFiles.forEach((file, index) => {
        const item = document.createElement("div");
        item.className = "file-item";

        const icon = document.createElement("div");
        icon.className = "file-item-icon";
        icon.textContent = "PDF";

        const details = document.createElement("div");
        details.className = "file-item-details";

        const name = document.createElement("strong");
        name.textContent = file.name;
        name.title = file.name;

        const size = document.createElement("span");
        size.textContent = formatFileSize(file.size);

        details.append(name, size);

        const removeButton = document.createElement("button");

        removeButton.type = "button";
        removeButton.className = "remove-file";
        removeButton.textContent = "×";
        removeButton.setAttribute(
            "aria-label",
            `Remove ${file.name}`
        );

        removeButton.addEventListener("click", () => {
            selectedFiles.splice(index, 1);

            renderFileList();

            showMessage("Resume removed.", "success");
        });

        item.append(icon, details, removeButton);

        fileList.appendChild(item);
    });
}

/* =========================================
   ADD FILES
========================================= */

function addFiles(fileCollection) {
    const files = Array.from(fileCollection || []);

    if (!files.length) return;

    let added = 0;
    const errors = [];

    for (const file of files) {
        const error = validateFile(file);

        if (error) {
            errors.push(error);
            continue;
        }

        const duplicate = selectedFiles.some(existing =>
            existing.name === file.name &&
            existing.size === file.size &&
            existing.lastModified === file.lastModified
        );

        if (duplicate) {
            errors.push(`${file.name} is already selected.`);
            continue;
        }

        if (selectedFiles.length >= MAX_FILES) {
            errors.push(`Maximum ${MAX_FILES} resumes allowed.`);
            break;
        }

        selectedFiles.push(file);
        added++;
    }

    renderFileList();

    if (errors.length) {
        showMessage(errors.slice(0, 3).join(" "), "error");
    } else if (added) {
        showMessage(
            `${added} resume(s) added successfully.`,
            "success"
        );
    }
}

/* =========================================
   FILE INPUT
========================================= */

resumeFiles?.addEventListener("change", function () {
    addFiles(this.files);
    this.value = "";
});

/* =========================================
   DRAG AND DROP
========================================= */

uploadBox?.addEventListener("dragover", event => {
    event.preventDefault();
    uploadBox.classList.add("drag-over");
});

uploadBox?.addEventListener("dragleave", event => {
    event.preventDefault();
    uploadBox.classList.remove("drag-over");
});

uploadBox?.addEventListener("drop", event => {
    event.preventDefault();
    uploadBox.classList.remove("drag-over");

    if (event.dataTransfer?.files) {
        addFiles(event.dataTransfer.files);
    }
});

/* =========================================
   SKILL TAGS
========================================= */

function createSkillTags(skills, className) {
    const container = document.createElement("div");

    container.className = `skill-tags ${className}`;

    if (!Array.isArray(skills) || !skills.length) {
        const empty = document.createElement("span");

        empty.className = "no-skills";
        empty.textContent = "None identified";

        container.appendChild(empty);
        return container;
    }

    skills.forEach(skill => {
        const tag = document.createElement("span");

        tag.className = "skill-tag";
        tag.textContent = String(skill);

        container.appendChild(tag);
    });

    return container;
}

/* =========================================
   AI SUMMARY
========================================= */

function openSummary(candidate) {
    const modal = $("summaryModal");

    if (!modal) return;

    const filename =
        candidate.filename || "Candidate Summary";

    const summary =
        candidate.ai_summary ||
        candidate.candidate_summary ||
        candidate.summary;

    $("summaryTitle").textContent = filename;

    if (typeof summary === "string" && summary.trim()) {
        $("summaryBody").textContent = summary;
    } else {
        $("summaryBody").textContent =
            "AI summary is not available for this candidate. " +
            "The backend must return an 'ai_summary' field in the " +
            "/rank-resumes response to display an actual AI-generated summary.";
    }

    modal.hidden = false;
}

$("closeSummary")?.addEventListener("click", () => {
    $("summaryModal").hidden = true;
});

$("summaryModal")?.addEventListener("click", event => {
    if (event.target === $("summaryModal")) {
        $("summaryModal").hidden = true;
    }
});

document.addEventListener("keydown", event => {
    if (event.key === "Escape" && $("summaryModal")) {
        $("summaryModal").hidden = true;
    }
});

/* =========================================
   RENDER RANKING
========================================= */

function renderRanking(ranking) {
    if (!rankingList) return;

    rankingList.replaceChildren();

    if (!Array.isArray(ranking) || !ranking.length) {
        const empty = document.createElement("p");

        empty.className = "no-results";
        empty.textContent =
            "No candidates were successfully analyzed.";

        rankingList.appendChild(empty);
        return;
    }

    ranking.forEach((candidate, index) => {
        const card = document.createElement("article");

        card.className = "candidate-card";

        const header = document.createElement("div");
        header.className = "candidate-header";

        const identity = document.createElement("div");
        identity.className = "candidate-identity";

        const rank = document.createElement("div");
        rank.className = "candidate-rank";

        rank.textContent = `#${candidate.rank ?? index + 1}`;

        const info = document.createElement("div");
        info.className = "candidate-info";

        const name = document.createElement("h4");

        name.textContent =
            candidate.filename || "Unnamed resume";

        const recommendation = document.createElement("span");

        recommendation.className = "recommendation";

        recommendation.textContent =
            candidate.recommendation || "Analysis completed";

        info.append(name, recommendation);
        identity.append(rank, info);

        const score = Number(candidate.match_score ?? 0);

        const safeScore = Number.isFinite(score)
            ? Math.max(0, Math.min(100, score))
            : 0;

        const scoreBox = document.createElement("div");
        scoreBox.className = "candidate-score";

        const scoreNumber = document.createElement("strong");
        scoreNumber.textContent = `${safeScore.toFixed(2)}%`;

        const scoreLabel = document.createElement("span");
        scoreLabel.textContent = "MATCH SCORE";

        scoreBox.append(scoreNumber, scoreLabel);

        header.append(identity, scoreBox);

        const progress = document.createElement("div");
        progress.className = "candidate-progress";

        const fill = document.createElement("div");
        fill.className = "candidate-progress-fill";

        fill.style.width = `${safeScore}%`;

        progress.appendChild(fill);

        const similarity = document.createElement("div");
        similarity.className = "candidate-similarity";

        const similarityLabel = document.createElement("span");
        similarityLabel.textContent = "Text similarity";

        const similarityValue = document.createElement("strong");

        const textScore = Number(
            candidate.text_similarity_score ?? 0
        );

        similarityValue.textContent =
            `${Number.isFinite(textScore) ? textScore.toFixed(2) : "0.00"}%`;

        similarity.append(similarityLabel, similarityValue);

        const skills = document.createElement("div");
        skills.className = "candidate-skills";

        const matchedHeading = document.createElement("strong");
        matchedHeading.textContent = "Matched skills";

        const matched = createSkillTags(
            candidate.matched_skills,
            "matched-skills"
        );

        const missingHeading = document.createElement("strong");
        missingHeading.textContent = "Missing skills";

        const missing = createSkillTags(
            candidate.missing_skills,
            "missing-skills"
        );

        skills.append(
            matchedHeading,
            matched,
            missingHeading,
            missing
        );

        const summaryButton = document.createElement("button");

        summaryButton.type = "button";
        summaryButton.className = "summary-btn";
        summaryButton.textContent = "✦ View AI Summary";

        summaryButton.addEventListener("click", () => {
            openSummary(candidate);
        });

        card.append(
            header,
            progress,
            similarity,
            skills,
            summaryButton
        );

        rankingList.appendChild(card);
    });
}

/* =========================================
   ANALYZE RESUMES
========================================= */

screeningForm?.addEventListener("submit", async event => {
    event.preventDefault();

    const description = jobDescription?.value.trim() || "";

    if (!description) {
        showMessage(
            "Please enter a job description.",
            "error"
        );

        jobDescription?.focus();
        return;
    }

    if (description.length > 20000) {
        showMessage(
            "Job description is too long.",
            "error"
        );

        return;
    }

    if (!selectedFiles.length) {
        showMessage(
            "Please select at least one PDF resume.",
            "error"
        );

        uploadBox?.scrollIntoView({
            behavior: "smooth"
        });

        return;
    }

    const invalidFile = selectedFiles.find(file =>
        validateFile(file)
    );

    if (invalidFile) {
        showMessage(
            validateFile(invalidFile),
            "error"
        );

        return;
    }

    const formData = new FormData();

    formData.append("job_description", description);

    selectedFiles.forEach(file => {
        formData.append("files", file);
    });

    if (analyzeButton) {
        analyzeButton.disabled = true;
        analyzeButton.textContent = "Analyzing resumes...";
    }

    showMessage("Resume analysis is in progress...");

    if (resultsSection) {
        resultsSection.hidden = true;
    }

    try {
        const response = await fetch("/rank-resumes", {
            method: "POST",
            body: formData,
            credentials: "same-origin"
        });

        const data = await response.json().catch(() => ({}));

        if (response.status === 401) {
            window.location.href = "/login";
            return;
        }

        if (!response.ok) {
            throw new Error(
                data.detail ||
                data.message ||
                "Resume analysis failed."
            );
        }

        latestRanking = Array.isArray(data.ranking)
            ? data.ranking
            : [];

        if (totalUploaded) {
            totalUploaded.textContent =
                data.total_uploaded ?? selectedFiles.length;
        }

        if (totalAnalyzed) {
            totalAnalyzed.textContent =
                data.successfully_analyzed ?? latestRanking.length;
        }

        if (totalFailed) {
            totalFailed.textContent =
                data.failed ?? 0;
        }

        renderRanking(latestRanking);

        if (resultsSection) {
            resultsSection.hidden = false;

            resultsSection.scrollIntoView({
                behavior: "smooth",
                block: "start"
            });
        }

        const failed = Number(data.failed || 0);

        if (failed > 0) {
            showMessage(
                `Analysis finished. ${failed} resume(s) could not be processed.`,
                "error"
            );
        } else {
            showMessage(
                "Resume screening completed successfully.",
                "success"
            );
        }

    } catch (error) {
        console.error("Screening error:", error);

        showMessage(
            error.message || "Something went wrong.",
            "error"
        );

    } finally {
        if (analyzeButton) {
            analyzeButton.disabled = false;

            analyzeButton.innerHTML =
                '<svg><use href="#i-search"/></svg><span>Analyze Resumes</span>';
        }
    }
});

/* =========================================
   CSV DOWNLOAD
========================================= */

function downloadCSV() {
    if (!latestRanking.length) {
        showMessage(
            "There are no screening results to download.",
            "error"
        );

        return;
    }

    const headers = [
        "Rank",
        "Filename",
        "Match Score",
        "Text Similarity Score",
        "Recommendation",
        "Matched Skills",
        "Missing Skills",
        "Resume Skills",
        "AI Summary"
    ];

    const escapeCSV = value =>
        `"${String(value ?? "").replace(/"/g, '""')}"`;

    const rows = latestRanking.map(candidate => [
        candidate.rank ?? "",
        candidate.filename ?? "",
        candidate.match_score ?? "",
        candidate.text_similarity_score ?? "",
        candidate.recommendation ?? "",

        Array.isArray(candidate.matched_skills)
            ? candidate.matched_skills.join("; ")
            : "",

        Array.isArray(candidate.missing_skills)
            ? candidate.missing_skills.join("; ")
            : "",

        Array.isArray(candidate.resume_skills)
            ? candidate.resume_skills.join("; ")
            : "",

        candidate.ai_summary ||
        candidate.candidate_summary ||
        candidate.summary ||
        ""
    ]);

    const csv = [
        headers.map(escapeCSV).join(","),
        ...rows.map(row =>
            row.map(escapeCSV).join(",")
        )
    ].join("\r\n");

    const blob = new Blob(
        ["\uFEFF" + csv],
        {
            type: "text/csv;charset=utf-8;"
        }
    );

    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");

    link.href = url;
    link.download = "resume_screening_results.csv";

    document.body.appendChild(link);

    link.click();
    link.remove();

    setTimeout(() => {
        URL.revokeObjectURL(url);
    }, 1000);
}

downloadButton?.addEventListener("click", downloadCSV);

/* =========================================
   EXPORT ALL CANDIDATES
========================================= */

$("exportBtn")?.addEventListener("click", () => {
    window.location.href = "/export-candidates";
});

/* =========================================
   INITIALIZATION
========================================= */

updateLimitText();
updateDescriptionCount();
renderFileList();
loadHRProfile();

console.log("ResumeAI Screening System initialized.");
