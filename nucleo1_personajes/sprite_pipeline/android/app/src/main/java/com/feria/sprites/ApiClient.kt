package com.feria.sprites

import android.net.Uri
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.asRequestBody
import org.json.JSONObject
import java.io.File
import java.io.IOException
import java.util.concurrent.TimeUnit

object ApiClient {
    const val BASE_URL = "http://127.0.0.1:8765"

    private val client = OkHttpClient.Builder()
        .connectTimeout(10, TimeUnit.SECONDS)
        .readTimeout(60, TimeUnit.SECONDS)
        .writeTimeout(30, TimeUnit.SECONDS)
        .build()

    suspend fun uploadPhoto(file: File, filename: String): UploadResult =
        withContext(Dispatchers.IO) {
            val request = Request.Builder()
                .url("$BASE_URL/api/photos")
                .header("X-Filename", filename)
                .post(file.asRequestBody("image/jpeg".toMediaType()))
                .build()
            val root = requestJson(request)
            UploadResult(
                ok = root.optBoolean("ok", false),
                filename = root.optString("filename"),
                pending = root.optInt("pending", 0),
            )
        }

    suspend fun uploadSpecial(
        folder: String,
        frames: File,
        preview: File,
    ): UploadResult = withContext(Dispatchers.IO) {
        uploadSpecialPart(folder, 1, frames)
        val root = uploadSpecialPart(folder, 2, preview)
        if (!root.optBoolean("ready", false)) {
            throw IOException("El servidor no confirmó el caso especial.")
        }
        UploadResult(
            ok = root.optBoolean("ok", false),
            filename = root.optString("folder", folder),
            pending = root.optInt("pending", 0),
        )
    }

    private fun uploadSpecialPart(
        folder: String,
        slot: Int,
        file: File,
    ): JSONObject {
        val request = Request.Builder()
            .url("$BASE_URL/api/photos/special")
            .header("X-Folder", folder)
            .header("X-Slot", slot.toString())
            .header("X-Filename", "$slot.jpg")
            .post(file.asRequestBody("image/jpeg".toMediaType()))
            .build()
        return requestJson(request)
    }

    suspend fun fetchStatus(): StatusEnvelope = withContext(Dispatchers.IO) {
        val root = requestJson(
            Request.Builder().url("$BASE_URL/api/status").get().build()
        )
        val status = root.getJSONObject("status")
        val pendingArray = root.optJSONArray("pending")
        val pendingNames = buildList {
            if (pendingArray != null) {
                for (index in 0 until pendingArray.length()) {
                    val item = pendingArray.optString(index).trim()
                    if (item.isNotEmpty()) add(item)
                }
            }
        }
        StatusEnvelope(
            status = RenderStatus(
                person = if (status.isNull("person")) null else status.optString("person").ifBlank { null },
                phase = status.optString("phase", "idle"),
                message = status.optString("message", ""),
                progress = status.optDouble("progress", 0.0),
                output = if (status.isNull("output")) null else status.optString("output").ifBlank { null },
            ),
            pending = pendingNames.size,
            pendingNames = pendingNames,
        )
    }

    suspend fun fetchPeople(): List<PersonResult> = withContext(Dispatchers.IO) {
        val root = requestJson(
            Request.Builder().url("$BASE_URL/api/people").get().build()
        )
        val array = root.optJSONArray("people") ?: return@withContext emptyList()
        buildList {
            for (index in 0 until array.length()) {
                val item = array.optJSONObject(index) ?: continue
                add(
                    PersonResult(
                        person = item.optString("person"),
                        completed = item.optBoolean("completed", false),
                        frameCount = item.optInt("frame_count", 0),
                        masterSheet = if (item.isNull("master_sheet")) null else item.optString("master_sheet"),
                        completedUtc = if (item.isNull("completed_utc")) null else item.optString("completed_utc"),
                    )
                )
            }
        }
    }

    fun fileUrl(person: String, path: String): String {
        val encodedPerson = Uri.encode(person)
        val encodedPath = Uri.encode(path)
        return "$BASE_URL/api/people/$encodedPerson/file?path=$encodedPath"
    }

    private fun requestJson(request: Request): JSONObject {
        client.newCall(request).execute().use { response ->
            val body = response.body?.string().orEmpty()
            if (!response.isSuccessful) {
                throw IOException("HTTP ${response.code}: ${body.take(180)}")
            }
            return JSONObject(body)
        }
    }
}
