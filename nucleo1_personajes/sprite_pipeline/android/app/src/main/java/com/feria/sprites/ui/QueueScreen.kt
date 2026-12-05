package com.feria.sprites.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import coil.compose.AsyncImage
import com.feria.sprites.QueueItemStatus
import com.feria.sprites.RenderQueueItem
import com.feria.sprites.UiState
import com.feria.sprites.prettyName

@Composable
fun ColumnScope.QueueScreen(
    state: UiState,
    onAddMore: () -> Unit,
    onRetry: (Long) -> Unit,
    onRemove: (Long) -> Unit,
    onOpenResult: (String) -> Unit,
    onClearCompleted: () -> Unit,
    onShowResults: () -> Unit,
) {
    val hasCompleted = state.queue.any { it.status == QueueItemStatus.DONE }

    Row(
        modifier = Modifier.fillMaxWidth(),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Text(
            text = "${state.activeQueueCount} en proceso · ${state.queue.size} total",
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            modifier = Modifier.weight(1f),
        )
        if (hasCompleted) {
            TextButton(onClick = onClearCompleted) {
                Text("Limpiar")
            }
        }
        TextButton(onClick = onShowResults) {
            Text("Resultados")
        }
    }

    val serverStatus = state.status
    val serverPerson = serverStatus?.person
    val trackedByLocal = serverPerson != null && state.queue.any { it.serverPersonId == serverPerson }
    if (serverStatus != null && serverStatus.phase !in setOf("idle", "done") && !trackedByLocal) {
        Card(
            modifier = Modifier.fillMaxWidth(),
            colors = CardDefaults.cardColors(
                containerColor = MaterialTheme.colorScheme.surfaceVariant,
            ),
        ) {
            Column(
                modifier = Modifier.padding(12.dp),
                verticalArrangement = Arrangement.spacedBy(4.dp),
            ) {
                Text(
                    text = "Servidor procesando: ${serverPerson?.let(::prettyName) ?: "trabajo externo"}",
                    style = MaterialTheme.typography.titleSmall,
                )
                Text(
                    text = serverStatus.message.ifBlank { serverStatus.phase },
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                LinearProgressIndicator(
                    progress = { serverStatus.progress.toFloat().coerceIn(0f, 1f) },
                    modifier = Modifier.fillMaxWidth(),
                )
            }
        }
    }

    if (state.queue.isEmpty()) {
        Box(
            modifier = Modifier
                .weight(1f)
                .fillMaxWidth(),
            contentAlignment = Alignment.Center,
        ) {
            Column(
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.spacedBy(6.dp),
            ) {
                Text(
                    text = "No hay peticiones en cola.",
                    style = MaterialTheme.typography.bodyLarge,
                )
                Text(
                    text = "Puedes capturar varias personas seguidas y se enviarán en orden.",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
        }
    } else {
        LazyColumn(
            modifier = Modifier
                .weight(1f)
                .fillMaxWidth(),
            verticalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            items(state.queue, key = { it.id }) { item ->
                QueueItemCard(
                    item = item,
                    onRetry = { onRetry(item.id) },
                    onRemove = { onRemove(item.id) },
                    onOpenResult = {
                        item.serverPersonId?.let(onOpenResult)
                    },
                )
            }
        }
    }

    Button(
        onClick = onAddMore,
        modifier = Modifier.fillMaxWidth(),
    ) {
        Text("+ Agregar otro luchador")
    }
}

@Composable
private fun QueueItemCard(
    item: RenderQueueItem,
    onRetry: () -> Unit,
    onRemove: () -> Unit,
    onOpenResult: () -> Unit,
) {
    val containerColor = when (item.status) {
        QueueItemStatus.ERROR -> MaterialTheme.colorScheme.errorContainer
        QueueItemStatus.DONE -> MaterialTheme.colorScheme.secondaryContainer
        else -> MaterialTheme.colorScheme.surfaceVariant
    }

    Card(
        modifier = Modifier.fillMaxWidth(),
        colors = CardDefaults.cardColors(containerColor = containerColor),
    ) {
        Column(
            modifier = Modifier.padding(12.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(12.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                AsyncImage(
                    model = item.photoFile,
                    contentDescription = item.displayName,
                    contentScale = ContentScale.Crop,
                    modifier = Modifier
                        .size(56.dp)
                        .clip(RoundedCornerShape(8.dp))
                        .background(Color(0xFFE7E5E4)),
                )
                Column(modifier = Modifier.weight(1f)) {
                    Text(
                        text = item.serverPersonId?.let(::prettyName) ?: item.displayName,
                        style = MaterialTheme.typography.titleSmall,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                    )
                    Text(
                        text = "${item.role.label}${if (item.specialMode) " · 2 fotos" else ""}",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                    Text(
                        text = statusLabel(item),
                        style = MaterialTheme.typography.bodySmall,
                    )
                }
            }

            when (item.status) {
                QueueItemStatus.UPLOADING -> {
                    LinearProgressIndicator(modifier = Modifier.fillMaxWidth())
                }

                QueueItemStatus.RENDERING -> {
                    LinearProgressIndicator(
                        progress = { item.progress.toFloat().coerceIn(0f, 1f) },
                        modifier = Modifier.fillMaxWidth(),
                    )
                }

                QueueItemStatus.ERROR -> {
                    if (!item.errorMessage.isNullOrBlank()) {
                        Text(
                            text = item.errorMessage,
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onErrorContainer,
                        )
                    }
                }

                else -> Unit
            }

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(8.dp, Alignment.End),
            ) {
                when (item.status) {
                    QueueItemStatus.WAITING -> {
                        TextButton(onClick = onRemove) {
                            Text("Quitar")
                        }
                    }

                    QueueItemStatus.ERROR -> {
                        TextButton(onClick = onRemove) {
                            Text("Quitar")
                        }
                        OutlinedButton(onClick = onRetry) {
                            Text("Reintentar")
                        }
                    }

                    QueueItemStatus.DONE -> {
                        TextButton(onClick = onRemove) {
                            Text("Quitar")
                        }
                        if (!item.serverPersonId.isNullOrBlank()) {
                            Button(onClick = onOpenResult) {
                                Text("Ver resultado")
                            }
                        }
                    }

                    else -> Unit
                }
            }
        }
    }
}

private fun statusLabel(item: RenderQueueItem): String = when (item.status) {
    QueueItemStatus.WAITING -> "Esperando turno de envío"
    QueueItemStatus.UPLOADING -> "Subiendo al servidor…"
    QueueItemStatus.QUEUED_ON_SERVER -> "En cola del servidor"
    QueueItemStatus.RENDERING -> {
        val pct = (item.progress * 100).toInt().coerceIn(0, 100)
        "$pct% · ${item.message.ifBlank { item.phase }}"
    }

    QueueItemStatus.DONE -> "Listo"
    QueueItemStatus.ERROR -> "Error"
}
