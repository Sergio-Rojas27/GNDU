package com.feria.sprites.ui

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.net.Uri
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.camera.core.CameraSelector
import androidx.camera.core.ImageCapture
import androidx.camera.core.ImageCaptureException
import androidx.camera.core.Preview
import androidx.camera.lifecycle.ProcessCameraProvider
import androidx.camera.view.PreviewView
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Button
import androidx.compose.material3.FilterChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.core.content.ContextCompat
import androidx.lifecycle.compose.LocalLifecycleOwner
import com.feria.sprites.Role
import com.feria.sprites.UiState
import java.io.File
import java.io.IOException

@Composable
fun ColumnScope.CameraScreen(
    state: UiState,
    onRoleChange: (Role) -> Unit,
    onNameChange: (String) -> Unit,
    onFramesCaptured: (File) -> Unit,
    onPreviewCaptured: (File) -> Unit,
    onSpecialModeChange: (Boolean) -> Unit,
    onContinue: () -> Unit,
    onError: (String) -> Unit,
    onShowQueue: () -> Unit,
    onShowResults: () -> Unit,
) {
    val context = LocalContext.current
    var hasCameraPermission by remember {
        mutableStateOf(
            ContextCompat.checkSelfPermission(context, Manifest.permission.CAMERA) ==
                PackageManager.PERMISSION_GRANTED
        )
    }
    val permissionLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { granted ->
        hasCameraPermission = granted
        if (!granted) onError("Se necesita permiso de cámara.")
    }
    var imageCapture by remember { mutableStateOf<ImageCapture?>(null) }
    val framesGalleryLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.GetContent()
    ) { uri ->
        if (uri != null) {
            try {
                onFramesCaptured(copyGalleryImage(context, uri))
            } catch (error: Exception) {
                onError(error.message ?: "No se pudo abrir la imagen de la galería.")
            }
        }
    }
    val previewGalleryLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.GetContent()
    ) { uri ->
        if (uri != null) {
            try {
                onPreviewCaptured(copyGalleryImage(context, uri))
            } catch (error: Exception) {
                onError(error.message ?: "No se pudo abrir la imagen de la galería.")
            }
        }
    }

    fun capturePhoto(onSaved: (File) -> Unit) {
        val capture = imageCapture
        if (capture == null) {
            onError("La cámara todavía no está lista.")
            return
        }
        val file = File(context.cacheDir, "captura_${System.currentTimeMillis()}.jpg")
        val options = ImageCapture.OutputFileOptions.Builder(file).build()
        capture.takePicture(
            options,
            ContextCompat.getMainExecutor(context),
            object : ImageCapture.OnImageSavedCallback {
                override fun onImageSaved(
                    outputFileResults: ImageCapture.OutputFileResults,
                ) {
                    onSaved(file)
                }

                override fun onError(exception: ImageCaptureException) {
                    onError(exception.message ?: "No se pudo capturar la foto.")
                }
            },
        )
    }

    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        Role.entries.forEach { role ->
            FilterChip(
                selected = state.role == role,
                onClick = { onRoleChange(role) },
                label = { Text(role.label) },
            )
        }
    }

    OutlinedTextField(
        value = state.name,
        onValueChange = onNameChange,
        label = { Text("Nombre") },
        placeholder = { Text("Nombre y apellido") },
        singleLine = true,
        modifier = Modifier.fillMaxWidth(),
    )

    Row(
        modifier = Modifier.fillMaxWidth(),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Column(modifier = Modifier.weight(1f)) {
            Text("Preview especial")
            Text(
                text = "2 fotos: frames + preview",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
        Switch(
            checked = state.specialMode,
            onCheckedChange = onSpecialModeChange,
        )
    }

    Box(
        modifier = Modifier
            .weight(1f)
            .fillMaxWidth()
            .clip(RoundedCornerShape(16.dp))
            .background(Color.Black),
    ) {
        if (hasCameraPermission) {
            CameraPreview(
                modifier = Modifier.fillMaxSize(),
                onReady = { imageCapture = it },
                onError = onError,
            )
        } else {
            Column(
                modifier = Modifier.fillMaxSize(),
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.Center,
            ) {
                Text("Permiso de cámara necesario", color = Color.White)
                Spacer(Modifier.height(8.dp))
                Button(
                    onClick = { permissionLauncher.launch(Manifest.permission.CAMERA) }
                ) {
                    Text("Permitir cámara")
                }
            }
        }
    }

    if (!state.specialMode) {
        Button(
            onClick = { capturePhoto { onFramesCaptured(it) } },
            enabled = hasCameraPermission && imageCapture != null && state.name.isNotBlank(),
            modifier = Modifier.fillMaxWidth(),
        ) {
            Text("Capturar foto")
        }

        OutlinedButton(
            onClick = { framesGalleryLauncher.launch("image/*") },
            enabled = state.name.isNotBlank(),
            modifier = Modifier.fillMaxWidth(),
        ) {
            Text("Cargar desde galería")
        }
    } else {
        Text(
            text = "Foto 1 · frames: ${if (state.photoFile != null) "lista" else "falta"}",
            style = MaterialTheme.typography.bodySmall,
        )
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            Button(
                onClick = { capturePhoto { onFramesCaptured(it) } },
                enabled = hasCameraPermission && imageCapture != null && state.name.isNotBlank(),
                modifier = Modifier.weight(1f),
            ) {
                Text("Cámara 1")
            }
            OutlinedButton(
                onClick = { framesGalleryLauncher.launch("image/*") },
                enabled = state.name.isNotBlank(),
                modifier = Modifier.weight(1f),
            ) {
                Text("Galería 1")
            }
        }

        Text(
            text = "Foto 2 · preview: ${if (state.specialPreviewFile != null) "lista" else "falta"}",
            style = MaterialTheme.typography.bodySmall,
        )
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            Button(
                onClick = { capturePhoto { onPreviewCaptured(it) } },
                enabled = hasCameraPermission && imageCapture != null && state.name.isNotBlank(),
                modifier = Modifier.weight(1f),
            ) {
                Text("Cámara 2")
            }
            OutlinedButton(
                onClick = { previewGalleryLauncher.launch("image/*") },
                enabled = state.name.isNotBlank(),
                modifier = Modifier.weight(1f),
            ) {
                Text("Galería 2")
            }
        }

        Button(
            onClick = onContinue,
            enabled = state.photoFile != null &&
                state.specialPreviewFile != null &&
                state.name.isNotBlank(),
            modifier = Modifier.fillMaxWidth(),
        ) {
            Text("Revisar y enviar")
        }
    }

    Text(
        text = "La foto se envía al render cuando la aceptes.",
        style = MaterialTheme.typography.bodySmall,
        color = MaterialTheme.colorScheme.onSurfaceVariant,
        modifier = Modifier.padding(bottom = 4.dp),
    )

    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        TextButton(
            onClick = onShowQueue,
            modifier = Modifier.weight(1f),
        ) {
            val label = when {
                state.activeQueueCount > 0 -> "Cola (${state.activeQueueCount})"
                state.queue.isNotEmpty() -> "Cola (${state.queue.size})"
                else -> "Cola"
            }
            Text(label)
        }
        TextButton(
            onClick = onShowResults,
            modifier = Modifier.weight(1f),
        ) {
            Text("Ver resultados")
        }
    }
}

private fun copyGalleryImage(context: Context, uri: Uri): File {
    val file = File(context.cacheDir, "galeria_${System.currentTimeMillis()}.jpg")
    try {
        val input = context.contentResolver.openInputStream(uri)
            ?: throw IOException("No se pudo leer la imagen seleccionada.")
        input.use { source ->
            file.outputStream().use { destination ->
                source.copyTo(destination)
            }
        }
        if (file.length() == 0L) {
            throw IOException("La imagen seleccionada está vacía.")
        }
        if (file.length() > 25L * 1024L * 1024L) {
            throw IOException("La imagen es demasiado grande; elegí otra.")
        }
        return file
    } catch (error: Exception) {
        file.delete()
        throw error
    }
}

@Composable
private fun CameraPreview(
    modifier: Modifier,
    onReady: (ImageCapture) -> Unit,
    onError: (String) -> Unit,
) {
    val context = LocalContext.current
    val lifecycleOwner = LocalLifecycleOwner.current
    val previewView = remember {
        PreviewView(context).apply {
            implementationMode = PreviewView.ImplementationMode.COMPATIBLE
            scaleType = PreviewView.ScaleType.FILL_CENTER
        }
    }
    val imageCapture = remember {
        ImageCapture.Builder()
            .setCaptureMode(ImageCapture.CAPTURE_MODE_MINIMIZE_LATENCY)
            .build()
    }

    LaunchedEffect(Unit) {
        onReady(imageCapture)
    }

    DisposableEffect(lifecycleOwner) {
        val future = ProcessCameraProvider.getInstance(context)
        val executor = ContextCompat.getMainExecutor(context)
        future.addListener(
            {
                try {
                    val provider = future.get()
                    val preview = Preview.Builder()
                        .build()
                        .also { it.setSurfaceProvider(previewView.surfaceProvider) }
                    provider.unbindAll()
                    provider.bindToLifecycle(
                        lifecycleOwner,
                        CameraSelector.DEFAULT_BACK_CAMERA,
                        preview,
                        imageCapture,
                    )
                } catch (error: Exception) {
                    onError(error.message ?: "No se pudo abrir la cámara.")
                }
            },
            executor,
        )
        onDispose {
            try {
                if (future.isDone) future.get().unbindAll()
            } catch (_: Exception) {
                // La cámara ya se liberó.
            }
        }
    }

    AndroidView(
        factory = { previewView },
        modifier = modifier,
    )
}
