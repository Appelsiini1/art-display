const apiBaseUrl =
  window.location.protocol === "http:" || window.location.protocol === "https:"
    ? window.location.origin
    : "http://localhost:9000";

const CURRENT_RATING_KEY = "currentRating";
const ALLOWED_RATINGS = ["all", "sfw", "nsfw"];

const metadataKeyInput = document.getElementById("metadata-key");
const metadataValueInput = document.getElementById("metadata-value");
const loadValueButton = document.getElementById("load-value-button");
const saveValueButton = document.getElementById("save-value-button");
const refreshAllButton = document.getElementById("refresh-all-button");
const statusMessage = document.getElementById("status-message");
const metadataListBody = document.getElementById("metadata-list-body");
const currentRatingValue = document.getElementById("current-rating-value");
const currentRatingStatus = document.getElementById("current-rating-status");
const ratingButtons = Array.from(document.querySelectorAll(".rating-button"));
const taggerProfileNameInput = document.getElementById("tagger-profile-name");
const taggerCreateProfileButton = document.getElementById("tagger-create-profile-button");
const taggerArtistSelect = document.getElementById("tagger-artist-select");
const taggerArtistProfileSelect = document.getElementById("tagger-artist-profile-select");
const taggerAssignProfileButton = document.getElementById("tagger-assign-profile-button");
const taggerUnassignProfileButton = document.getElementById("tagger-unassign-profile-button");
const taggerArtistsBody = document.getElementById("tagger-artists-body");
const taggerProfileStatus = document.getElementById("tagger-profile-status");
const taggerWeightProfileSelect = document.getElementById("tagger-weight-profile-select");
const taggerWeightModelSelect = document.getElementById("tagger-weight-model-select");
const taggerWeightValue = document.getElementById("tagger-weight-value");
const taggerSaveWeightButton = document.getElementById("tagger-save-weight-button");
const taggerThresholdModelSelect = document.getElementById("tagger-threshold-model-select");
const taggerThresholdCategorySelect = document.getElementById("tagger-threshold-category-select");
const taggerThresholdValue = document.getElementById("tagger-threshold-value");
const taggerSaveThresholdButton = document.getElementById("tagger-save-threshold-button");

function setStatus(message, isError = false) {
  statusMessage.textContent = message;
  statusMessage.classList.toggle("status-error", isError);
}

function setCurrentRatingStatus(message, isError = false) {
  currentRatingStatus.textContent = message;
  currentRatingStatus.classList.toggle("status-error", isError);
}

function setTaggerProfileStatus(message, isError = false) {
  taggerProfileStatus.textContent = message;
  taggerProfileStatus.classList.toggle("status-error", isError);
}

function renderCurrentRating(value) {
  currentRatingValue.textContent = value;
  ratingButtons.forEach((button) => {
    const isActive = button.dataset.rating === value;
    button.classList.toggle("active", isActive);
    button.disabled = isActive;
  });
}

async function saveCurrentRating(rating) {
  if (!ALLOWED_RATINGS.includes(rating)) {
    setCurrentRatingStatus(`Invalid rating '${rating}'.`, true);
    return;
  }

  setCurrentRatingStatus("Saving current rating...");

  try {
    const response = await fetch(
      `${apiBaseUrl}/api/metadata?name=${encodeURIComponent(CURRENT_RATING_KEY)}&value=${encodeURIComponent(
        rating,
      )}`,
      { method: "POST" },
    );

    if (!response.ok) {
      throw new Error(`Server responded ${response.status}`);
    }

    renderCurrentRating(rating);
    await fetchMetadataList();
    setCurrentRatingStatus(`Current rating set to '${rating}'.`);
  } catch (error) {
    console.error(error);
    setCurrentRatingStatus("Failed to save current rating.", true);
  }
}

async function fetchCurrentRating() {
  setCurrentRatingStatus("Loading current rating...");

  try {
    const response = await fetch(
      `${apiBaseUrl}/api/metadata/get?name=${encodeURIComponent(CURRENT_RATING_KEY)}`,
    );

    if (!response.ok) {
      if (response.status === 404) {
        await saveCurrentRating("sfw");
        return;
      }
      throw new Error(`Server responded ${response.status}`);
    }

    const payload = await response.json();
    const value = payload?.value || "sfw";

    if (!payload?.value) {
      await saveCurrentRating(value);
      return;
    }

    renderCurrentRating(value);
    setCurrentRatingStatus(`Current rating is '${value}'.`);
  } catch (error) {
    console.error(error);
    setCurrentRatingStatus("Failed to load current rating.", true);
    renderCurrentRating("sfw");
  }
}

async function fetchMetadataList() {
  setStatus("Loading metadata values...");

  try {
    const response = await fetch(`${apiBaseUrl}/api/metadata/get/all`);
    if (!response.ok) {
      throw new Error(`Server responded ${response.status}`);
    }
    const payload = await response.json();
    renderMetadataList(payload.metadata || []);
    setStatus(`Loaded ${payload.metadata?.length || 0} metadata values.`);
  } catch (error) {
    console.error(error);
    setStatus("Failed to load metadata values.", true);
  }
}

function renderMetadataList(values) {
  metadataListBody.innerHTML = "";
  const filteredValues = Array.isArray(values)
    ? values.filter((entry) => entry.name !== CURRENT_RATING_KEY)
    : [];

  if (!Array.isArray(filteredValues) || filteredValues.length === 0) {
    const emptyRow = document.createElement("tr");
    emptyRow.innerHTML = `<td colspan="2" class="metadata-empty">No metadata values found.</td>`;
    metadataListBody.appendChild(emptyRow);
    return;
  }

  filteredValues.forEach((entry) => {
    const row = document.createElement("tr");
    row.innerHTML = `<td>${escapeHtml(entry.name || "")}</td><td>${escapeHtml(entry.value || "")}</td>`;
    metadataListBody.appendChild(row);
  });
}

function escapeHtml(value) {
  return String(value)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

async function loadMetadataValue() {
  const key = metadataKeyInput.value.trim();
  if (!key) {
    setStatus("Enter a metadata key to load.", true);
    return;
  }

  setStatus("Loading metadata value...");
  try {
    const response = await fetch(`${apiBaseUrl}/api/metadata/get?name=${encodeURIComponent(key)}`);
    if (!response.ok) {
      if (response.status === 404) {
        setStatus(`Metadata key '${key}' not found.`, true);
        return;
      }
      throw new Error(`Server responded ${response.status}`);
    }

    const payload = await response.json();
    metadataValueInput.value = payload.value || "";
    setStatus(`Loaded value for '${key}'.`);
  } catch (error) {
    console.error(error);
    setStatus("Failed to load metadata value.", true);
  }
}

async function saveMetadataValue() {
  const key = metadataKeyInput.value.trim();
  const value = metadataValueInput.value.trim();
  if (!key) {
    setStatus("Enter a metadata key before saving.", true);
    return;
  }

  setStatus("Saving metadata value...");
  try {
    const response = await fetch(
      `${apiBaseUrl}/api/metadata?name=${encodeURIComponent(key)}&value=${encodeURIComponent(value)}`,
      { method: "POST" },
    );

    if (!response.ok) {
      throw new Error(`Server responded ${response.status}`);
    }

    setStatus(`Saved metadata key '${key}'.`);
    await fetchMetadataList();
  } catch (error) {
    console.error(error);
    setStatus("Failed to save metadata value.", true);
  }
}

async function fetchTaggerConfiguration() {
  setTaggerProfileStatus("Loading tagger configuration...");
  try {
    const response = await fetch(`${apiBaseUrl}/api/tagger/configuration`);
    if (!response.ok) throw new Error(`Server responded ${response.status}`);
    const payload = await response.json();

    taggerArtistProfileSelect.innerHTML = "";
    taggerWeightProfileSelect.innerHTML = "";
    (payload.profiles || []).forEach((profile) => {
      const option = document.createElement("option");
      option.value = profile.id;
      option.textContent = profile.name;
      taggerArtistProfileSelect.appendChild(option);

      const weightOption = document.createElement("option");
      weightOption.value = profile.id;
      weightOption.textContent = profile.name;
      taggerWeightProfileSelect.appendChild(weightOption);
    });

    taggerArtistSelect.innerHTML = "";
    taggerArtistsBody.innerHTML = "";
    (payload.artists || []).forEach((artist) => {
      const artistOption = document.createElement("option");
      artistOption.value = artist.artist_name;
      artistOption.textContent = artist.artist_name;
      taggerArtistSelect.appendChild(artistOption);

      const row = document.createElement("tr");
      row.innerHTML = `<td>${escapeHtml(artist.artist_name)}</td><td>${escapeHtml(artist.profile_name || "Unassigned / default")}</td>`;
      taggerArtistsBody.appendChild(row);
    });

    setTaggerProfileStatus(`Loaded ${(payload.artists || []).length} artist folders.`);
  } catch (error) {
    console.error(error);
    setTaggerProfileStatus("Failed to load tagger configuration.", true);
  }
}

async function createTaggerProfile() {
  const name = taggerProfileNameInput.value.trim();
  if (!name) {
    setTaggerProfileStatus("Enter a profile name.", true);
    return;
  }
  try {
    const response = await fetch(`${apiBaseUrl}/api/tagger/profiles`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name }),
    });
    if (!response.ok) throw new Error(`Server responded ${response.status}`);
    taggerProfileNameInput.value = "";
    await fetchTaggerConfiguration();
    setTaggerProfileStatus(`Created profile '${name}'.`);
  } catch (error) {
    console.error(error);
    setTaggerProfileStatus("Failed to create profile.", true);
  }
}

async function assignTaggerArtist(unassign = false) {
  const artistName = taggerArtistSelect.value;
  const profileId = taggerArtistProfileSelect.value;
  if (!artistName) {
    setTaggerProfileStatus("Select an artist folder.", true);
    return;
  }
  try {
    const response = await fetch(
      `${apiBaseUrl}/api/tagger/artists/${encodeURIComponent(artistName)}/profile`,
      unassign
        ? { method: "DELETE" }
        : { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ profileId }) },
    );
    if (!response.ok) throw new Error(`Server responded ${response.status}`);
    await fetchTaggerConfiguration();
    setTaggerProfileStatus(unassign ? `Unassigned '${artistName}'.` : `Assigned '${artistName}'.`);
  } catch (error) {
    console.error(error);
    setTaggerProfileStatus("Failed to update artist assignment.", true);
  }
}

async function saveTaggerWeight() {
  const profileId = taggerWeightProfileSelect.value;
  const modelName = taggerWeightModelSelect.value;
  const weight = Number(taggerWeightValue.value);
  if (!profileId || !Number.isFinite(weight) || weight < 0) {
    setTaggerProfileStatus("Select a profile and enter a non-negative weight.", true);
    return;
  }
  try {
    const response = await fetch(`${apiBaseUrl}/api/tagger/profiles/${encodeURIComponent(profileId)}/weights`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ modelName, modelVersion: "*", weight }),
    });
    if (!response.ok) throw new Error(`Server responded ${response.status}`);
    setTaggerProfileStatus(`Saved ${modelName} weight ${weight}.`);
  } catch (error) {
    console.error(error);
    setTaggerProfileStatus("Failed to save model weight.", true);
  }
}

async function saveTaggerThreshold() {
  const modelName = taggerThresholdModelSelect.value;
  const category = taggerThresholdCategorySelect.value;
  const threshold = Number(taggerThresholdValue.value);
  if (modelName === "joytag" && category === "rating") {
    setTaggerProfileStatus("JoyTag does not provide supported ratings; EVA-02 owns ratings.", true);
    return;
  }
  if (!Number.isFinite(threshold) || threshold < 0 || threshold > 1) {
    setTaggerProfileStatus("Enter a threshold between 0 and 1.", true);
    return;
  }
  try {
    const response = await fetch(`${apiBaseUrl}/api/tagger/thresholds`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ modelName, modelVersion: "*", category, threshold }),
    });
    if (!response.ok) throw new Error(`Server responded ${response.status}`);
    setTaggerProfileStatus(`Saved ${modelName} ${category} threshold ${threshold}.`);
  } catch (error) {
    console.error(error);
    setTaggerProfileStatus("Failed to save threshold.", true);
  }
}

ratingButtons.forEach((button) => {
  button.addEventListener("click", () => {
    saveCurrentRating(button.dataset.rating);
  });
});

loadValueButton.addEventListener("click", loadMetadataValue);
saveValueButton.addEventListener("click", saveMetadataValue);
refreshAllButton.addEventListener("click", fetchMetadataList);
if (taggerCreateProfileButton) taggerCreateProfileButton.addEventListener("click", createTaggerProfile);
if (taggerAssignProfileButton) taggerAssignProfileButton.addEventListener("click", () => assignTaggerArtist(false));
if (taggerUnassignProfileButton) taggerUnassignProfileButton.addEventListener("click", () => assignTaggerArtist(true));
if (taggerSaveWeightButton) taggerSaveWeightButton.addEventListener("click", saveTaggerWeight);
if (taggerSaveThresholdButton) taggerSaveThresholdButton.addEventListener("click", saveTaggerThreshold);

fetchCurrentRating().then(() => fetchMetadataList());
fetchTaggerConfiguration();
