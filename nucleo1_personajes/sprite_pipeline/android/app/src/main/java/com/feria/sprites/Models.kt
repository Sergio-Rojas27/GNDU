package com.feria.sprites

import java.io.File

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
    val pendingNames: List<String> = emptyList(),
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

enum class QueueItemStatus {
    WAITING,
    UPLOADING,
    QUEUED_ON_SERVER,
    RENDERING,
    DONE,
    ERROR,
}

data class RenderQueueItem(
    val id: Long,
    val role: Role,
    val displayName: String,
    val folder: String,
    val specialMode: Boolean,
    val photoFile: File,
    val specialPreviewFile: File? = null,
    val serverPersonId: String? = null,
    val status: QueueItemStatus = QueueItemStatus.WAITING,
    val phase: String = "",
    val message: String = "En cola para enviar",
    val progress: Double = 0.0,
    val errorMessage: String? = null,
)
