package com.feria.sprites

data class RenderStatus(
    val person: String?,
    val phase: String,
    val message: String,
    val progress: Double,
    val output: String?,
)

data class StatusEnvelope(
    val status: RenderStatus,
    val pending: Int,
)

data class UploadResult(
    val ok: Boolean,
    val filename: String,
    val pending: Int,
)

data class PersonResult(
    val person: String,
    val completed: Boolean,
    val frameCount: Int,
    val masterSheet: String?,
    val completedUtc: String?,
)
