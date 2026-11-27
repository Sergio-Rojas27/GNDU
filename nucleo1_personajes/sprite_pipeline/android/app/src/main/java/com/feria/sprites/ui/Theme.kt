package com.feria.sprites.ui

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color

private val FeriaColors = lightColorScheme(
    primary = Color(0xFF111827),
    onPrimary = Color.White,
    secondary = Color(0xFFB91C1C),
    onSecondary = Color.White,
    background = Color(0xFFF5F5F3),
    surface = Color.White,
    onSurface = Color(0xFF111827),
    surfaceVariant = Color(0xFFE7E5E4),
    onSurfaceVariant = Color(0xFF57534E),
)

@Composable
fun FeriaSpritesTheme(content: @Composable () -> Unit) {
    MaterialTheme(
        colorScheme = FeriaColors,
        content = content,
    )
}
