package com.feria.sprites.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawing
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import com.feria.sprites.AppScreen
import com.feria.sprites.AppViewModel

@Composable
fun FeriaSpritesApp(viewModel: AppViewModel) {
    val state by viewModel.state.collectAsState()

    Surface(
        modifier = Modifier.fillMaxSize(),
        color = MaterialTheme.colorScheme.background,
    ) {
        when (state.screen) {
            AppScreen.CAMERA -> ScreenScaffold(
                title = "Nuevo luchador",
                serverConnected = state.serverConnected,
                error = state.error,
                onClearError = viewModel::clearError,
            ) {
                CameraScreen(
                    state = state,
                    onRoleChange = viewModel::setRole,
                    onNameChange = viewModel::setName,
                    onFramesCaptured = viewModel::onPhotoCaptured,
                    onPreviewCaptured = viewModel::onSpecialPreviewCaptured,
                    onSpecialModeChange = viewModel::setSpecialMode,
                    onContinue = viewModel::continueToReview,
                    onError = viewModel::showError,
                    onShowQueue = viewModel::openQueue,
                    onShowResults = viewModel::openResultsBrowser,
                )
            }

            AppScreen.REVIEW -> ScreenScaffold(
                title = "Revisar foto",
                serverConnected = state.serverConnected,
                error = state.error,
                onClearError = viewModel::clearError,
            ) {
                ReviewScreen(
                    state = state,
                    onRetake = viewModel::retake,
                    onSend = { viewModel.sendRender(openQueueAfter = true) },
                    onEnqueueAndContinue = { viewModel.sendRender(openQueueAfter = false) },
                )
            }

            AppScreen.QUEUE -> ScreenScaffold(
                title = "Cola de renders",
                serverConnected = state.serverConnected,
                error = state.error,
                onClearError = viewModel::clearError,
            ) {
                QueueScreen(
                    state = state,
                    onAddMore = viewModel::backToCamera,
                    onRetry = viewModel::retryQueueItem,
                    onRemove = viewModel::removeQueueItem,
                    onOpenResult = viewModel::openQueueResult,
                    onClearCompleted = viewModel::clearCompletedQueue,
                    onShowResults = viewModel::openResultsBrowser,
                )
            }

            AppScreen.PROGRESS -> ScreenScaffold(
                title = "Generando sprites",
                serverConnected = state.serverConnected,
                error = state.error,
                onClearError = viewModel::clearError,
            ) {
                ProgressScreen(
                    state = state,
                    onCancel = viewModel::cancelRender,
                )
            }

            AppScreen.RESULTS_LIST -> ScreenScaffold(
                title = "Resultados",
                serverConnected = state.serverConnected,
                error = state.error,
                onClearError = viewModel::clearError,
            ) {
                ResultsListScreen(
                    state = state,
                    onOpen = viewModel::openPerson,
                    onRefresh = viewModel::refreshResults,
                    onBack = viewModel::backToCamera,
                )
            }

            AppScreen.RESULTS -> ScreenScaffold(
                title = "Resultado",
                serverConnected = state.serverConnected,
                error = state.error,
                onClearError = viewModel::clearError,
            ) {
                ResultsScreen(
                    state = state,
                    onNew = viewModel::newRender,
                    onBack = viewModel::openResultsBrowser,
                )
            }
        }
    }
}

@Composable
private fun ScreenScaffold(
    title: String,
    serverConnected: Boolean?,
    error: String?,
    onClearError: () -> Unit,
    content: @Composable ColumnScope.() -> Unit,
) {
    Column(
        modifier = Modifier
            .fillMaxSize()
            .windowInsetsPadding(WindowInsets.safeDrawing)
            .padding(20.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.SpaceBetween,
        ) {
            Text(
                text = title,
                style = MaterialTheme.typography.headlineSmall,
            )
            if (serverConnected != null) {
                Surface(
                    shape = RoundedCornerShape(999.dp),
                    color = if (serverConnected) {
                        Color(0xFFDCFCE7)
                    } else {
                        MaterialTheme.colorScheme.errorContainer
                    },
                ) {
                    Text(
                        text = if (serverConnected) "USB OK" else "Sin USB",
                        style = MaterialTheme.typography.labelSmall,
                        color = if (serverConnected) {
                            Color(0xFF166534)
                        } else {
                            MaterialTheme.colorScheme.onErrorContainer
                        },
                        modifier = Modifier.padding(horizontal = 10.dp, vertical = 4.dp),
                    )
                }
            }
        }
        if (error != null) {
            Card(
                modifier = Modifier.fillMaxWidth(),
                colors = CardDefaults.cardColors(
                    containerColor = MaterialTheme.colorScheme.errorContainer,
                ),
            ) {
                Column(modifier = Modifier.padding(12.dp)) {
                    Text(
                        text = error,
                        color = MaterialTheme.colorScheme.onErrorContainer,
                    )
                    TextButton(
                        onClick = onClearError,
                        modifier = Modifier.align(Alignment.End),
                    ) {
                        Text("Cerrar")
                    }
                }
            }
        }
        content()
    }
}
