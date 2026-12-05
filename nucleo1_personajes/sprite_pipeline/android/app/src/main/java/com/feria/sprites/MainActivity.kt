package com.feria.sprites

import android.os.Bundle
import android.view.WindowManager
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.lifecycle.viewmodel.compose.viewModel
import com.feria.sprites.ui.FeriaSpritesApp
import com.feria.sprites.ui.FeriaSpritesTheme

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        setContent {
            FeriaSpritesTheme {
                val viewModel: AppViewModel = viewModel()
                FeriaSpritesApp(viewModel)
            }
        }
    }
}
