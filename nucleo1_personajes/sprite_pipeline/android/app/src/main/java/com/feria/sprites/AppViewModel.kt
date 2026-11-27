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

enum class AppScreen { CAMERA, REVIEW, PROGRESS, RESULTS_LIST, RESULTS }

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
    val people: List<PersonResult> = emptyList(),
    val loadingPeople: Boolean = false,
    val uploading: Boolean = false,
    val error: String? = null,
)

class AppViewModel : ViewModel() {
    private val _state = MutableStateFlow(UiState())
    val state: StateFlow<UiState> = _state.asStateFlow()

    private var pollJob: Job? = null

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

    fun sendRender() {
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
        val filename = "$folder.jpg"

        pollJob?.cancel()
        _state.update {
            it.copy(
                screen = AppScreen.PROGRESS,
                uploading = true,
                error = null,
                status = null,
                statusIsMine = false,
                personId = null,
            )
        }

        viewModelScope.launch {
            try {
                val upload = if (current.specialMode && preview != null) {
                    ApiClient.uploadSpecial(folder, photo, preview)
                } else {
                    ApiClient.uploadPhoto(photo, filename)
                }
                val person = if (current.specialMode) {
                    upload.filename.ifBlank { folder }
                } else {
                    upload.filename.substringBeforeLast('.')
                }
                _state.update {
                    it.copy(
                        uploading = false,
                        personId = person,
                        pending = upload.pending,
                    )
                }
                startPolling(person)
            } catch (error: Exception) {
                _state.update {
                    it.copy(
                        uploading = false,
                        screen = AppScreen.REVIEW,
                        error = error.message ?: "No se pudo enviar la foto.",
                    )
                }
            }
        }
    }

    private fun startPolling(person: String) {
        pollJob = viewModelScope.launch {
            while (isActive) {
                try {
                    val envelope = ApiClient.fetchStatus()
                    val mine = envelope.status.person == person
                    _state.update {
                        it.copy(
                            status = envelope.status,
                            statusIsMine = mine,
                            pending = envelope.pending,
                            error = null,
                        )
                    }
                    if (mine && envelope.status.phase == "done") {
                        val people = ApiClient.fetchPeople()
                        _state.update {
                            it.copy(
                                people = people,
                                screen = AppScreen.RESULTS,
                            )
                        }
                        return@launch
                    }
                    if (mine && envelope.status.phase == "error") {
                        _state.update {
                            it.copy(
                                error = envelope.status.message.ifBlank {
                                    "El render falló."
                                }
                            )
                        }
                        return@launch
                    }
                } catch (error: Exception) {
                    _state.update {
                        it.copy(
                            error = error.message
                                ?: "Sin conexión con el servidor."
                        )
                    }
                }
                delay(1_000)
            }
        }
    }

    fun cancelRender() {
        pollJob?.cancel()
        pollJob = null
        _state.update {
            it.copy(
                screen = AppScreen.CAMERA,
                photoFile = null,
                specialPreviewFile = null,
                personId = null,
                status = null,
                statusIsMine = false,
                pending = 0,
                uploading = false,
                error = null,
            )
        }
    }

    fun newRender() {
        pollJob?.cancel()
        pollJob = null
        _state.update {
            it.copy(
                screen = AppScreen.CAMERA,
                photoFile = null,
                specialPreviewFile = null,
                personId = null,
                status = null,
                statusIsMine = false,
                pending = 0,
                uploading = false,
                error = null,
            )
        }
    }

    override fun onCleared() {
        pollJob?.cancel()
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
