package com.feria.sprites.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import androidx.compose.ui.unit.dp
import coil.compose.AsyncImage
import com.feria.sprites.ApiClient
import com.feria.sprites.UiState
import com.feria.sprites.prettyName

@Composable
fun ColumnScope.ResultsScreen(
    state: UiState,
    onNew: () -> Unit,
) {
    val personId = state.personId
    if (personId.isNullOrBlank()) {
        Text("No hay resultados disponibles.")
        return
    }

    val person = state.people.firstOrNull { it.person == personId }
    val masterPath = person?.masterSheet ?: "master_sheet_180.png"
    var fullUrl by remember { mutableStateOf<String?>(null) }

    Column(
        modifier = Modifier
            .weight(1f)
            .fillMaxWidth()
            .verticalScroll(rememberScrollState()),
        verticalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        Text(
            text = prettyName(personId),
            style = MaterialTheme.typography.titleLarge,
        )
        Text(
            text = "${person?.frameCount ?: 0} frames · render completado",
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )

        val masterUrl = ApiClient.fileUrl(personId, masterPath)
        AsyncImage(
            model = masterUrl,
            contentDescription = "Lámina maestra",
            contentScale = ContentScale.Fit,
            modifier = Modifier
                .fillMaxWidth()
                .heightIn(max = 420.dp)
                .clip(RoundedCornerShape(10.dp))
                .background(Color(0xFFE7E5E4))
                .clickable { fullUrl = masterUrl },
        )

        Text(
            text = "Hojas",
            style = MaterialTheme.typography.titleSmall,
            modifier = Modifier.padding(top = 8.dp),
        )

        for (row in 0 until 3) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                for (column in 0 until 2) {
                    val index = row * 2 + column + 1
                    if (index <= 5) {
                        val sheetUrl = ApiClient.fileUrl(
                            personId,
                            "hojas/hoja_0$index.png",
                        )
                        AsyncImage(
                            model = sheetUrl,
                            contentDescription = "Hoja $index",
                            contentScale = ContentScale.Fit,
                            modifier = Modifier
                                .weight(1f)
                                .aspectRatio(1f)
                                .clip(RoundedCornerShape(8.dp))
                                .background(Color(0xFFE7E5E4))
                                .clickable { fullUrl = sheetUrl },
                        )
                    } else {
                        Spacer(Modifier.weight(1f))
                    }
                }
            }
        }

        Button(
            onClick = onNew,
            modifier = Modifier
                .fillMaxWidth()
                .padding(top = 12.dp),
        ) {
            Text("Nuevo render")
        }
    }

    val url = fullUrl
    if (url != null) {
        Dialog(
            onDismissRequest = { fullUrl = null },
            properties = DialogProperties(usePlatformDefaultWidth = false),
        ) {
            Surface(
                modifier = Modifier.fillMaxSize(),
                color = Color.Black,
            ) {
                Box(modifier = Modifier.fillMaxSize()) {
                    AsyncImage(
                        model = url,
                        contentDescription = null,
                        contentScale = ContentScale.Fit,
                        modifier = Modifier
                            .fillMaxSize()
                            .padding(12.dp)
                            .clickable { fullUrl = null },
                    )
                    TextButton(
                        onClick = { fullUrl = null },
                        modifier = Modifier
                            .align(Alignment.TopEnd)
                            .padding(8.dp),
                    ) {
                        Text("Cerrar", color = Color.White)
                    }
                }
            }
        }
    }
}
