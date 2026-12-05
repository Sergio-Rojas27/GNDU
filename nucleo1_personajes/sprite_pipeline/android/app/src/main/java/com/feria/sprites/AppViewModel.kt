package com.feria.sprites

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import java.io.File
import java.text.Normalizer

enum class AppScreen { CAMERA, REVIEW, PROGRESS, QUEUE, RESULTS_LIST, RESULTS }

enum class Role(val prefix: String, val label: String) {
    PROFESOR("profesor", "Profesor"),
    ESTUDIANTE("estudiante", "Estudiante"),
}

data class UiState(
    val screen: AppScreen = AppScreen.CAMERA,
    val role: Role = Role.ESTUDIANTE,
    val name: String = "",
    val photoFile: File? = null,
    val specialMode: Boolean = false,
    val specialPreviewFile: File? = null,
    val personId: String? = null,
    val status: RenderStatus? = null,
    val statusIsMine: Boolean = false,
    val pending: Int = 0,
    val serverPendingNames: List<String> = emptyList(),
    val queue: List<RenderQueueItem> = emptyList(),
    val people: List<PersonResult> = emptyList(),
    val loadingPeople: Boolean = false,
    val uploading: Boolean = false,
    val serverConnected: Boolean? = null,
    val error: String? = null,
) {
    val activeQueueCount: Int
        get() = queue.count {
            it.status == QueueItemStatus.WAITING ||
                it.status == QueueItemStatus.UPLOADING ||
                it.status == QueueItemStatus.QUEUED_ON_SERVER ||
                it.status == QueueItemStatus.RENDERING
        }
}

class AppViewModel : ViewModel() {
    private val _state = MutableStateFlow(UiState())
    val state: StateFlow<UiState> = _state.asStateFlow()

    private var pollJob: Job? = null
    private var uploadJob: Job? = null
    private var healthJob: Job? = null
    private var nextQueueId: Long = 1L

    init {
        startConnectionMonitor()
    }

    private fun startConnectionMonitor() {
        healthJob?.cancel()
        healthJob = viewModelScope.launch {
            var wasDisconnected = false
            while (isActive) {
                val ok = ApiClient.pingHealth()
                _state.update { it.copy(serverConnected = ok) }
                if (ok && wasDisconnected) {
                    // Al reconectar USB, reintenta automáticamente subidas fallidas.
                    val hadUploadError = _state.value.queue.any {
                        it.status == QueueItemStatus.ERROR && it.serverPersonId == null
                    }
                    if (hadUploadError) {
                        _state.update { current ->
                            current.copy(
                                queue = current.queue.map { item ->
                                    if (item.status == QueueItemStatus.ERROR && item.serverPersonId == null) {
                                        item.copy(
                                            status = QueueItemStatus.WAITING,
                                            message = "Reconectado · reintentando…",
                                            errorMessage = null,
                                        )
                                    } else {
                                        item
                                    }
                                }
                            )
                        }
                        ensureQueueUploader()
                        ensureQueuePolling()
                    }
                }
                wasDisconnected = !ok
                delay(if (ok) 3_000 else 1_500)
            }
        }
    }

    fun setRole(role: Role) = _state.update { it.copy(role = role) }

    fun setName(name: String) = _state.update { it.copy(name = name) }

    fun clearError() = _state.update { it.copy(error = null) }

    fun showError(message: String) = _state.update { it.copy(error = message) }

    fun setSpecialMode(enabled: Boolean) {
        _state.update {
            it.copy(
                specialMode = enabled,
                specialPreviewFile = if (enabled) it.specialPreviewFile else null,
                screen = if (!enabled && it.photoFile != null) {
                    AppScreen.REVIEW
                } else {
                    it.screen
                },
                error = null,
            )
        }
    }

    fun onPhotoCaptured(file: File) {
        val special = _state.value.specialMode
        _state.update {
            it.copy(
                photoFile = file,
                specialPreviewFile = if (special) it.specialPreviewFile else null,
                screen = if (special) AppScreen.CAMERA else AppScreen.REVIEW,
                error = null,
            )
        }
    }

    fun onSpecialPreviewCaptured(file: File) {
        _state.update {
            it.copy(specialPreviewFile = file, error = null)
        }
    }

    fun continueToReview() {
        val current = _state.value
        if (current.name.isBlank()) {
            _state.update { it.copy(error = "Escribe el nombre.") }
            return
        }
        if (current.photoFile == null) {
            _state.update { it.copy(error = "Falta la foto de frames.") }
            return
        }
        if (current.specialMode && current.specialPreviewFile == null) {
            _state.update { it.copy(error = "Falta la foto para el preview especial.") }
            return
        }
        _state.update { it.copy(screen = AppScreen.REVIEW, error = null) }
    }

    fun retake() {
        _state.update {
            it.copy(
                screen = AppScreen.CAMERA,
                photoFile = null,
                specialPreviewFile = null,
                error = null,
            )
        }
    }

    fun openResultsBrowser() {
        _state.update {
            it.copy(
                screen = AppScreen.RESULTS_LIST,
                loadingPeople = true,
                error = null,
            )
        }
        loadPeople()
    }

    fun refreshResults() {
        _state.update { it.copy(loadingPeople = true, error = null) }
        loadPeople()
    }

    private fun loadPeople() {
        viewModelScope.launch {
            try {
                val people = ApiClient.fetchPeople()
                _state.update {
                    it.copy(
                        people = people,
                        loadingPeople = false,
                        error = null,
                    )
                }
            } catch (error: Exception) {
                _state.update {
                    it.copy(
                        loadingPeople = false,
                        error = error.message
                            ?: "No se pudieron cargar los resultados.",
                    )
                }
            }
        }
    }

    fun openPerson(person: String) {
        _state.update {
            it.copy(
                personId = person,
                screen = AppScreen.RESULTS,
                error = null,
            )
        }
    }

    fun backToCamera() {
        _state.update {
            it.copy(screen = AppScreen.CAMERA, error = null)
        }
    }

    fun openQueue() {
        _state.update {
            it.copy(screen = AppScreen.QUEUE, error = null)
        }
        ensureQueuePolling()
    }

    fun sendRender(openQueueAfter: Boolean = true) {
        val current = _state.value
        val name = current.name.trim()
        if (name.isBlank()) {
            _state.update { it.copy(error = "Escribe el nombre.") }
            return
        }
        val photo = current.photoFile
        if (photo == null) {
            _state.update { it.copy(error = "No hay una foto para enviar.") }
            return
        }
        val preview = current.specialPreviewFile
        if (current.specialMode && preview == null) {
            _state.update {
                it.copy(error = "Falta la foto para el preview especial.")
            }
            return
        }
        val folder = "${current.role.prefix}_${slugify(name)}"
        val item = RenderQueueItem(
            id = nextQueueId++,
            role = current.role,
            displayName = name,
            folder = folder,
            specialMode = current.specialMode,
            photoFile = photo,
            specialPreviewFile = preview,
        )

        _state.update {
            it.copy(
                screen = if (openQueueAfter) AppScreen.QUEUE else AppScreen.CAMERA,
                name = "",
                photoFile = null,
                specialPreviewFile = null,
                queue = it.queue + item,
                error = null,
            )
        }

        ensureQueueUploader()
        ensureQueuePolling()
    }

    fun removeQueueItem(itemId: Long) {
        _state.update { current ->
            val filtered = current.queue.filterNot { item ->
                item.id == itemId && (
                    item.status == QueueItemStatus.WAITING ||
                        item.status == QueueItemStatus.ERROR ||
                        item.status == QueueItemStatus.DONE
                    )
            }
            current.copy(queue = filtered)
        }
    }

    fun retryQueueItem(itemId: Long) {
        _state.update { current ->
            val updated = current.queue.map { item ->
                if (item.id == itemId && item.status == QueueItemStatus.ERROR) {
                    item.copy(
                        status = QueueItemStatus.WAITING,
                        phase = "",
                        message = "Reintentando envío…",
                        progress = 0.0,
                        errorMessage = null,
                    )
                } else {
                    item
                }
            }
            current.copy(queue = updated, error = null)
        }
        ensureQueueUploader()
        ensureQueuePolling()
    }

    fun clearCompletedQueue() {
        _state.update { current ->
            current.copy(
                queue = current.queue.filterNot { it.status == QueueItemStatus.DONE }
            )
        }
    }

    fun openQueueResult(personId: String) {
        _state.update {
            it.copy(
                personId = personId,
                screen = AppScreen.RESULTS,
                error = null,
            )
        }
        if (_state.value.people.none { it.person == personId }) {
            loadPeople()
        }
    }

    private fun updateQueueItem(
        itemId: Long,
        transform: (RenderQueueItem) -> RenderQueueItem,
    ) {
        _state.update { current ->
            current.copy(
                queue = current.queue.map { item ->
                    if (item.id == itemId) transform(item) else item
                }
            )
        }
    }

    private fun ensureQueueUploader() {
        if (uploadJob?.isActive == true) return
        uploadJob = viewModelScope.launch {
            while (isActive) {
                val next = _state.value.queue.firstOrNull {
                    it.status == QueueItemStatus.WAITING
                } ?: break

                updateQueueItem(next.id) {
                    it.copy(
                        status = QueueItemStatus.UPLOADING,
                        message = "Subiendo foto…",
                        errorMessage = null,
                    )
                }

                try {
                    val upload = if (next.specialMode && next.specialPreviewFile != null) {
                        ApiClient.uploadSpecial(
                            next.folder,
                            next.photoFile,
                            next.specialPreviewFile,
                        )
                    } else {
                        ApiClient.uploadPhoto(next.photoFile, "${next.folder}.jpg")
                    }
                    val person = if (next.specialMode) {
                        upload.filename.ifBlank { next.folder }
                    } else {
                        upload.filename.substringBeforeLast('.')
                    }
                    updateQueueItem(next.id) {
                        it.copy(
                            serverPersonId = person,
                            status = QueueItemStatus.QUEUED_ON_SERVER,
                            message = "En cola del servidor",
                            errorMessage = null,
                        )
                    }
                    _state.update { it.copy(pending = upload.pending) }
                    ensureQueuePolling()
                } catch (error: Exception) {
                    updateQueueItem(next.id) {
                        it.copy(
                            status = QueueItemStatus.ERROR,
                            message = "Error al subir",
                            errorMessage = error.message ?: "No se pudo enviar la foto.",
                        )
                    }
                }
            }
        }
    }

    private fun ensureQueuePolling() {
        if (pollJob?.isActive == true) return
        pollJob = viewModelScope.launch {
            var lastServerPerson: String? = null
            var lastPendingCount = -1
            while (isActive) {
                val snap = _state.value
                val hasActiveServerWork = snap.queue.any {
                    it.status == QueueItemStatus.QUEUED_ON_SERVER ||
                        it.status == QueueItemStatus.RENDERING ||
                        it.status == QueueItemStatus.UPLOADING ||
                        it.status == QueueItemStatus.WAITING
                }
                if (!hasActiveServerWork && snap.screen != AppScreen.QUEUE) {
                    return@launch
                }

                try {
                    val envelope = ApiClient.fetchStatus()
                    val serverPerson = envelope.status.person
                    val pendingSet = envelope.pendingNames
                        .map { it.substringBeforeLast('.') }
                        .toSet()

                    val shouldRefreshPeople =
                        (envelope.status.phase == "done" && serverPerson != null) ||
                            (lastServerPerson != null && lastServerPerson != serverPerson) ||
                            (lastPendingCount > envelope.pending)

                    var latestPeople = _state.value.people
                    if (shouldRefreshPeople) {
                        try {
                            latestPeople = ApiClient.fetchPeople()
                        } catch (_: Exception) {
                            // Mantiene la última lista conocida si falla temporalmente.
                        }
                    }
                    val completedIds = latestPeople
                        .filter { it.completed }
                        .map { it.person }
                        .toSet()

                    _state.update { current ->
                        val updatedQueue = current.queue.map { item ->
                            val targetId = item.serverPersonId ?: return@map item
                            if (item.status != QueueItemStatus.QUEUED_ON_SERVER &&
                                item.status != QueueItemStatus.RENDERING
                            ) {
                                return@map item
                            }
                            if (serverPerson == targetId) {
                                when (envelope.status.phase) {
                                    "done" -> item.copy(
                                        status = QueueItemStatus.DONE,
                                        phase = "done",
                                        progress = 1.0,
                                        message = "Render completado",
                                        errorMessage = null,
                                    )

                                    "error" -> item.copy(
                                        status = QueueItemStatus.ERROR,
                                        phase = "error",
                                        message = "Error en render",
                                        errorMessage = envelope.status.message.ifBlank {
                                            "El render falló."
                                        },
                                    )

                                    else -> item.copy(
                                        status = QueueItemStatus.RENDERING,
                                        phase = envelope.status.phase,
                                        progress = envelope.status.progress,
                                        message = envelope.status.message.ifBlank {
                                            envelope.status.phase
                                        },
                                        errorMessage = null,
                                    )
                                }
                            } else if (targetId !in pendingSet && targetId in completedIds) {
                                item.copy(
                                    status = QueueItemStatus.DONE,
                                    phase = "done",
                                    progress = 1.0,
                                    message = "Render completado",
                                    errorMessage = null,
                                )
                            } else if (targetId in pendingSet) {
                                item.copy(
                                    status = QueueItemStatus.QUEUED_ON_SERVER,
                                    message = "En cola del servidor",
                                )
                            } else {
                                item
                            }
                        }

                        current.copy(
                            status = envelope.status,
                            pending = envelope.pending,
                            serverPendingNames = envelope.pendingNames,
                            people = latestPeople,
                            queue = updatedQueue,
                        )
                    }

                    lastServerPerson = serverPerson
                    lastPendingCount = envelope.pending
                } catch (_: Exception) {
                    // Reintenta en el siguiente ciclo sin bloquear la navegación.
                }
                delay(1_500)
            }
        }
    }

    fun cancelRender() {
        _state.update {
            it.copy(
                screen = AppScreen.CAMERA,
                photoFile = null,
                specialPreviewFile = null,
                personId = null,
                uploading = false,
                error = null,
            )
        }
    }

    fun newRender() {
        _state.update {
            it.copy(
                screen = AppScreen.CAMERA,
                photoFile = null,
                specialPreviewFile = null,
                personId = null,
                uploading = false,
                error = null,
            )
        }
    }

    override fun onCleared() {
        pollJob?.cancel()
        uploadJob?.cancel()
        healthJob?.cancel()
        super.onCleared()
    }

    private fun slugify(value: String): String {
        val normalized = Normalizer.normalize(value, Normalizer.Form.NFD)
        val ascii = normalized.replace(Regex("\\p{M}+"), "")
        return ascii
            .lowercase()
            .replace(Regex("[^a-z0-9]+"), "_")
            .trim('_')
            .ifBlank { "persona" }
    }
}

fun prettyName(personId: String): String {
    val clean = personId
        .removePrefix("profesor_")
        .removePrefix("estudiante_")
        .replace('_', ' ')
        .trim()
    if (clean.isBlank()) return personId
    return clean.split(' ').joinToString(" ") { word ->
        word.replaceFirstChar { it.uppercase() }
    }
}
