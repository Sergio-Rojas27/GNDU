package com.feria.sprites.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.unit.dp
import coil.compose.AsyncImage
import com.feria.sprites.UiState

@Composable
fun ColumnScope.ReviewScreen(
    state: UiState,
    onRetake: () -> Unit,
    onSend: () -> Unit,
    onEnqueueAndContinue: () -> Unit,
) {
    AsyncImage(
        model = state.photoFile,
        contentDescription = "Foto capturada",
        contentScale = ContentScale.Fit,
        modifier = Modifier
            .weight(1f)
            .fillMaxWidth()
            .clip(RoundedCornerShape(12.dp))
            .background(Color(0xFFE7E5E4)),
    )

    if (state.specialMode && state.specialPreviewFile != null) {
        Text(
            text = "Preview especial · foto 2",
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
        AsyncImage(
            model = state.specialPreviewFile,
            contentDescription = "Foto para el preview especial",
            contentScale = ContentScale.Fit,
            modifier = Modifier
                .fillMaxWidth()
                .height(150.dp)
                .clip(RoundedCornerShape(12.dp))
                .background(Color(0xFFE7E5E4)),
        )
    }

    Text(
        text = "${state.role.label} · ${state.name}",
        style = MaterialTheme.typography.bodyLarge,
    )
    Text(
        text = "Revisa que la cara y la ropa se vean bien antes de enviar.",
        style = MaterialTheme.typography.bodySmall,
        color = MaterialTheme.colorScheme.onSurfaceVariant,
    )

    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        OutlinedButton(
            onClick = onRetake,
            modifier = Modifier.weight(1f),
        ) {
            Text(if (state.specialMode) "Cambiar fotos" else "Repetir")
        }
        OutlinedButton(
            onClick = onEnqueueAndContinue,
            modifier = Modifier.weight(1f),
        ) {
            Text("Encolar y seguir")
        }
    }

    Button(
        onClick = onSend,
        modifier = Modifier.fillMaxWidth(),
    ) {
        Text("Agregar a la cola y ver progreso")
    }
}
