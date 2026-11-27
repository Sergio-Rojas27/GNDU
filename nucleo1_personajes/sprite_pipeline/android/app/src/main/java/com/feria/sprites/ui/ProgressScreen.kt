package com.feria.sprites.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.feria.sprites.UiState
import com.feria.sprites.prettyName

@Composable
fun ColumnScope.ProgressScreen(
    state: UiState,
    onCancel: () -> Unit,
) {
    Column(
        modifier = Modifier
            .weight(1f)
            .fillMaxWidth(),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Center,
    ) {
        Text(
            text = state.personId?.let(::prettyName) ?: "Preparando envío",
            style = MaterialTheme.typography.titleMedium,
        )
        Text(
            text = "El render puede tardar unos minutos.",
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            textAlign = TextAlign.Center,
            modifier = Modifier.padding(top = 4.dp, bottom = 24.dp),
        )

        val status = state.status
        if (state.uploading) {
            CircularProgressIndicator()
            Text(
                text = "Subiendo foto…",
                style = MaterialTheme.typography.bodyMedium,
                modifier = Modifier.padding(top = 16.dp),
            )
        } else if (status != null && state.statusIsMine) {
            Text(
                text = status.message.ifBlank { status.phase },
                style = MaterialTheme.typography.bodyMedium,
                textAlign = TextAlign.Center,
            )
            LinearProgressIndicator(
                progress = { status.progress.toFloat().coerceIn(0f, 1f) },
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(top = 16.dp),
            )
            Text(
                text = "${(status.progress * 100).toInt()}% · ${status.phase}",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.padding(top = 8.dp),
            )
        } else {
            CircularProgressIndicator()
            Text(
                text = if (state.pending > 0) {
                    "En cola (${state.pending} foto${if (state.pending == 1) "" else "s"})"
                } else {
                    "Esperando al pipeline…"
                },
                style = MaterialTheme.typography.bodyMedium,
                modifier = Modifier.padding(top = 16.dp),
            )
        }

        OutlinedButton(
            onClick = onCancel,
            modifier = Modifier.padding(top = 32.dp),
        ) {
            Text("Cancelar")
        }
    }
}
