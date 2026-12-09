import { Router } from "express";
import { execQuery } from "../modules/database";

const router = Router();

router.get("/api/tagger/configuration", async (_req, res) => {
  try {
    const [profiles, artists, thresholds, weights] = await Promise.all([
      execQuery(
        "SELECT id, name, is_default, updated_at FROM tagger_profiles ORDER BY name",
      ),
      execQuery(`
        SELECT d.artist_name,
               d.discovered_at,
               d.last_seen_at,
               p.id AS profile_id,
               p.name AS profile_name
        FROM tagger_discovered_artists d
        LEFT JOIN tagger_artist_profiles ap ON ap.artist_name = d.artist_name
        LEFT JOIN tagger_profiles p ON p.id = ap.profile_id
        ORDER BY d.artist_name
      `),
      execQuery(
        "SELECT model_name, model_version, category, threshold, updated_at FROM tagger_model_threshold_profiles ORDER BY model_name, model_version, category",
      ),
      execQuery(
        "SELECT profile_id, model_name, model_version, weight, updated_at FROM tagger_profile_model_weights ORDER BY profile_id, model_name, model_version",
      ),
    ]);

    res.status(200).send({
      profiles: profiles?.rows ?? [],
      artists: artists?.rows ?? [],
      thresholds: thresholds?.rows ?? [],
      weights: weights?.rows ?? [],
    });
  } catch (error: any) {
    res.status(500).send({ error: error.message });
  }
});

router.get("/api/tagger/profiles", async (_req, res) => {
  try {
    const result = await execQuery(
      "SELECT id, name, is_default, updated_at FROM tagger_profiles ORDER BY name",
    );
    res.status(200).send({ profiles: result?.rows ?? [] });
  } catch (error: any) {
    res.status(500).send({ error: error.message });
  }
});

router.get("/api/tagger/artists", async (_req, res) => {
  try {
    const result = await execQuery(`
      SELECT d.artist_name,
             d.discovered_at,
             d.last_seen_at,
             p.id AS profile_id,
             p.name AS profile_name
      FROM tagger_discovered_artists d
      LEFT JOIN tagger_artist_profiles ap ON ap.artist_name = d.artist_name
      LEFT JOIN tagger_profiles p ON p.id = ap.profile_id
      ORDER BY d.artist_name
    `);
    res.status(200).send({ artists: result?.rows ?? [] });
  } catch (error: any) {
    res.status(500).send({ error: error.message });
  }
});

router.post("/api/tagger/profiles", async (req, res) => {
  const name = typeof req.body?.name === "string" ? req.body.name.trim() : "";
  const isDefault = req.body?.isDefault === true;
  if (!name) {
    res.status(400).send({ error: "Profile name is required." });
    return;
  }
  try {
    if (isDefault) {
      await execQuery(
        "UPDATE tagger_profiles SET is_default = FALSE WHERE is_default = TRUE",
      );
    }
    const result = await execQuery({
      text: `INSERT INTO tagger_profiles (name, is_default)
             VALUES ($1, $2)
             ON CONFLICT (name) DO UPDATE
             SET is_default = EXCLUDED.is_default, updated_at = now()
             RETURNING id, name, is_default, updated_at`,
      values: [name, isDefault],
    });
    res.status(200).send({ profile: result?.rows?.[0] });
  } catch (error: any) {
    res.status(500).send({ error: error.message });
  }
});

router.put("/api/tagger/profiles/:profileId/weights", async (req, res) => {
  const profileId = req.params.profileId;
  const modelName =
    typeof req.body?.modelName === "string" ? req.body.modelName.trim() : "";
  const modelVersion =
    typeof req.body?.modelVersion === "string"
      ? req.body.modelVersion.trim()
      : "*";
  const weight = Number(req.body?.weight);
  if (!modelName || !Number.isFinite(weight) || weight < 0) {
    res
      .status(400)
      .send({ error: "Model name and a non-negative weight are required." });
    return;
  }
  try {
    await execQuery({
      text: `INSERT INTO tagger_profile_model_weights (profile_id, model_name, model_version, weight)
             VALUES ($1, $2, $3, $4)
             ON CONFLICT (profile_id, model_name, model_version)
             DO UPDATE SET weight = EXCLUDED.weight, updated_at = now()`,
      values: [profileId, modelName, modelVersion || "*", weight],
    });
    res
      .status(200)
      .send({
        profileId,
        modelName,
        modelVersion: modelVersion || "*",
        weight,
      });
  } catch (error: any) {
    res.status(500).send({ error: error.message });
  }
});

router.put("/api/tagger/thresholds", async (req, res) => {
  const modelName =
    typeof req.body?.modelName === "string" ? req.body.modelName.trim() : "";
  const modelVersion =
    typeof req.body?.modelVersion === "string"
      ? req.body.modelVersion.trim()
      : "*";
  const category =
    typeof req.body?.category === "string" ? req.body.category.trim() : "";
  const threshold = Number(req.body?.threshold);
  if (
    !modelName ||
    !["general", "character", "rating"].includes(category) ||
    !Number.isFinite(threshold) ||
    threshold < 0 ||
    threshold > 1
  ) {
    res
      .status(400)
      .send({ error: "Valid model, category, and threshold are required." });
    return;
  }
  if (modelName === "joytag" && category === "rating") {
    res
      .status(400)
      .send({
        error: "JoyTag ratings are not supported; ratings use EVA-02 only.",
      });
    return;
  }
  try {
    await execQuery({
      text: `INSERT INTO tagger_model_threshold_profiles (model_name, model_version, category, threshold)
             VALUES ($1, $2, $3, $4)
             ON CONFLICT (model_name, model_version, category)
             DO UPDATE SET threshold = EXCLUDED.threshold, updated_at = now()`,
      values: [modelName, modelVersion || "*", category, threshold],
    });
    res
      .status(200)
      .send({
        modelName,
        modelVersion: modelVersion || "*",
        category,
        threshold,
      });
  } catch (error: any) {
    res.status(500).send({ error: error.message });
  }
});

router.put("/api/tagger/artists/:artistName/profile", async (req, res) => {
  const artistName = req.params.artistName;
  const profileId =
    typeof req.body?.profileId === "string" ? req.body.profileId.trim() : "";
  if (!profileId) {
    res.status(400).send({ error: "Profile ID is required." });
    return;
  }
  try {
    await execQuery({
      text: `INSERT INTO tagger_artist_profiles (artist_name, profile_id)
             VALUES ($1, $2)
             ON CONFLICT (artist_name)
             DO UPDATE SET profile_id = EXCLUDED.profile_id, updated_at = now()`,
      values: [artistName, profileId],
    });
    res.status(200).send({ artistName, profileId });
  } catch (error: any) {
    res.status(500).send({ error: error.message });
  }
});

router.delete("/api/tagger/artists/:artistName/profile", async (req, res) => {
  const artistName = req.params.artistName;
  try {
    await execQuery({
      text: "DELETE FROM tagger_artist_profiles WHERE artist_name = $1",
      values: [artistName],
    });
    res.status(200).send({ artistName, profileId: null });
  } catch (error: any) {
    res.status(500).send({ error: error.message });
  }
});

export default router;
