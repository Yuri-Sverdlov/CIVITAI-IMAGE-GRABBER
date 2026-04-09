/* Global State */
const state = {
    currentJobId: null,
    eventSource: null,
    isDownloading: false
};

/* DOM Elements */
const modeSelect = document.getElementById("mode");
const form = document.getElementById("download-form");
const logContainer = document.getElementById("log-container");
const progressBar = document.getElementById("progress-bar");
const statDownloaded = document.getElementById("stat-downloaded");
const statSkipped = document.getElementById("stat-skipped");
const statTotal = document.getElementById("stat-total");
const historyTbody = document.getElementById("history-tbody");
const historySearch = document.getElementById("history-search");

/* Mode Change Handler */
modeSelect.addEventListener("change", () => {
    const mode = modeSelect.value;
    
    // Hide all mode-specific inputs
    document.getElementById("group-usernames").style.display = "none";
    document.getElementById("group-model-ids").style.display = "none";
    document.getElementById("group-tags").style.display = "none";
    document.getElementById("group-model-version-ids").style.display = "none";
    document.getElementById("group-filter-tags").style.display = "none";
    document.getElementById("group-deep-scan").style.display = "none";
    
    // Show relevant inputs based on mode
    if (mode === "1") {
        document.getElementById("group-usernames").style.display = "block";
        document.getElementById("group-filter-tags").style.display = "block";
        document.getElementById("group-deep-scan").style.display = "block";
    } else if (mode === "2") {
        document.getElementById("group-model-ids").style.display = "block";
    } else if (mode === "3") {
        document.getElementById("group-tags").style.display = "block";
    } else if (mode === "4") {
        document.getElementById("group-model-version-ids").style.display = "block";
        document.getElementById("group-filter-tags").style.display = "block";
    }
});

/* Form Submit Handler */
form.addEventListener("submit", async (e) => {
    e.preventDefault();
    
    if (state.isDownloading) {
        alert("A download is already in progress");
        return;
    }
    
    const mode = parseInt(modeSelect.value);
    const requestData = {
        mode: mode,
        quality: parseInt(document.getElementById("quality").value),
        redownload: document.getElementById("redownload").checked ? 1 : 2,
        max_images: document.getElementById("max_images").value ? parseInt(document.getElementById("max_images").value) : null,
        filter_tags: document.getElementById("filter_tags").value.trim() || null,
        disable_prompt_check: document.getElementById("disable_prompt_check").checked,
        no_videos: document.getElementById("no_videos").checked,
        semaphore_limit: parseInt(document.getElementById("semaphore_limit").value),
        deep_scan: document.getElementById("deep_scan").checked
    };
    
    // Add mode-specific data
    if (mode === 1) {
        requestData.usernames = document.getElementById("usernames").value.trim();
        if (!requestData.usernames) {
            alert("Please enter at least one username");
            return;
        }
    } else if (mode === 2) {
        requestData.model_ids = document.getElementById("model_ids").value.trim();
        if (!requestData.model_ids) {
            alert("Please enter at least one model ID");
            return;
        }
    } else if (mode === 3) {
        requestData.tags = document.getElementById("tags").value.trim();
        if (!requestData.tags) {
            alert("Please enter at least one tag");
            return;
        }
    } else if (mode === 4) {
        requestData.model_version_ids = document.getElementById("model_version_ids").value.trim();
        if (!requestData.model_version_ids) {
            alert("Please enter at least one model version ID");
            return;
        }
    }
    
    try {
        // Start download
        const response = await fetch("/api/download", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(requestData)
        });
        
        if (!response.ok) throw new Error("Failed to start download");
        
        const data = await response.json();
        state.currentJobId = data.job_id;
        state.isDownloading = true;
        
        // Clear previous logs
        logContainer.innerHTML = "";
        resetProgress();
        
        // Start streaming logs
        streamJobProgress(data.job_id);
        
    } catch (error) {
        alert("Error starting download: " + error.message);
    }
});

/* Stream Job Progress */
function streamJobProgress(jobId) {
    state.eventSource = new EventSource(`/api/jobs/${jobId}/stream`);
    
    state.eventSource.onmessage = (event) => {
        if (event.data === "[DONE]") {
            state.eventSource.close();
            state.isDownloading = false;
            return;
        }
        
        try {
            const chunk = JSON.parse(event.data);
            
            if (chunk.type === "log") {
                addLogEntry(chunk.text);
            } else if (chunk.type === "progress") {
                updateProgress(chunk.downloaded, chunk.skipped, chunk.total);
            } else if (chunk.type === "done") {
                addLogEntry(`✅ Download completed! Downloaded: ${chunk.stats.downloaded}, Skipped: ${chunk.stats.skipped}`);
                updateProgress(chunk.stats.downloaded, chunk.stats.skipped, chunk.stats.total);
            } else if (chunk.type === "error") {
                addLogEntry(`❌ Error: ${chunk.text}`, true);
            }
        } catch (e) {
            console.error("Failed to parse SSE data:", e);
        }
    };
    
    state.eventSource.onerror = () => {
        state.eventSource.close();
        state.isDownloading = false;
        addLogEntry("❌ Connection lost", true);
    };
}

/* Add Log Entry */
function addLogEntry(text, isError = false) {
    const entry = document.createElement("div");
    entry.className = "log-entry" + (isError ? " error" : "");
    entry.textContent = text;
    logContainer.appendChild(entry);
    logContainer.scrollTop = logContainer.scrollHeight;
}

/* Update Progress */
function updateProgress(downloaded, skipped, total) {
    statDownloaded.textContent = downloaded;
    statSkipped.textContent = skipped;
    statTotal.textContent = total;
    
    if (total > 0) {
        const percent = ((downloaded + skipped) / total) * 100;
        progressBar.style.width = percent + "%";
    }
}

/* Reset Progress */
function resetProgress() {
    statDownloaded.textContent = "0";
    statSkipped.textContent = "0";
    statTotal.textContent = "0";
    progressBar.style.width = "0%";
}

/* Clear Log Button */
document.getElementById("clear-log").addEventListener("click", () => {
    logContainer.innerHTML = '<div class="log-placeholder">Log cleared</div>';
    resetProgress();
});

/* Tab Switching */
document.querySelectorAll(".tab").forEach(tab => {
    tab.addEventListener("click", () => {
        const tabName = tab.dataset.tab;
        
        // Update tab buttons
        document.querySelectorAll(".tab").forEach(t => t.classList.remove("active"));
        tab.classList.add("active");
        
        // Update tab content
        document.querySelectorAll(".tab-content").forEach(content => content.classList.remove("active"));
        document.getElementById(`tab-${tabName}`).classList.add("active");
        
        // Load history if history tab is opened
        if (tabName === "history") {
            loadHistory();
        }
    });
});

/* Load History */
async function loadHistory() {
    try {
        const response = await fetch("/api/history");
        if (!response.ok) throw new Error("Failed to load history");
        
        const data = await response.json();
        renderHistory(data.history);
    } catch (error) {
        historyTbody.innerHTML = `<tr><td colspan="5" class="loading">Error loading history: ${error.message}</td></tr>`;
    }
}

/* Render History Table */
function renderHistory(history) {
    if (!history || history.length === 0) {
        historyTbody.innerHTML = '<tr><td colspan="5" class="loading">No history found</td></tr>';
        return;
    }
    
    historyTbody.innerHTML = history.map(item => `
        <tr>
            <td>${item.download_date || "N/A"}</td>
            <td>${item.target_value || "N/A"}</td>
            <td>${item.target_type || "N/A"}</td>
            <td>${item.quality || "N/A"}</td>
            <td style="max-width: 300px; overflow: hidden; text-overflow: ellipsis;" title="${item.path}">${item.path}</td>
        </tr>
    `).join("");
}

/* History Search Filter */
historySearch.addEventListener("input", (e) => {
    const searchTerm = e.target.value.toLowerCase();
    const rows = historyTbody.querySelectorAll("tr");
    
    rows.forEach(row => {
        const text = row.textContent.toLowerCase();
        row.style.display = text.includes(searchTerm) ? "" : "none";
    });
});

/* Refresh History Button */
document.getElementById("refresh-history").addEventListener("click", loadHistory);

/* Initialize */
modeSelect.dispatchEvent(new Event("change"));
