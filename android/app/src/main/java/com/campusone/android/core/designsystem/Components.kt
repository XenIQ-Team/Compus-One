package com.campusone.android.core.designsystem

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.defaultMinSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.focus.onFocusChanged
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.Dialog

enum class CampusButtonVariant { OUTLINE, SOLID, DESTRUCTIVE }

enum class CampusBadgeTone { NEUTRAL, SUCCESS, WARNING, INFO, DESTRUCTIVE }

@Composable
fun CampusButton(
    text: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    variant: CampusButtonVariant = CampusButtonVariant.OUTLINE,
    enabled: Boolean = true
) {
    val colors = CampusTheme.colors
    val container = when (variant) {
        CampusButtonVariant.SOLID -> colors.primary
        CampusButtonVariant.DESTRUCTIVE -> colors.destructiveSubtleBg
        CampusButtonVariant.OUTLINE -> colors.background
    }
    val content = when (variant) {
        CampusButtonVariant.SOLID -> colors.primaryForeground
        CampusButtonVariant.DESTRUCTIVE -> colors.destructive
        CampusButtonVariant.OUTLINE -> colors.foreground
    }
    val border = when (variant) {
        CampusButtonVariant.SOLID -> colors.primary
        CampusButtonVariant.DESTRUCTIVE -> colors.destructiveSubtleBorder
        CampusButtonVariant.OUTLINE -> colors.inputBorder
    }

    val shape = RoundedCornerShape(6.dp)
    Surface(
        modifier = modifier
            .defaultMinSize(minHeight = 48.dp)
            .clip(shape)
            .clickable(enabled = enabled, role = Role.Button, onClick = onClick),
        shape = shape,
        color = if (enabled) container else colors.muted,
        contentColor = if (enabled) content else colors.mutedForeground,
        border = BorderStroke(1.dp, if (enabled) border else colors.border)
    ) {
        Box(
            modifier = Modifier.padding(horizontal = 16.dp, vertical = 12.dp),
            contentAlignment = Alignment.Center
        ) {
            Text(
                text = text,
                style = MaterialTheme.typography.bodyMedium.copy(fontWeight = FontWeight.Medium)
            )
        }
    }
}

@Composable
fun CampusCard(
    modifier: Modifier = Modifier,
    muted: Boolean = false,
    content: @Composable ColumnScope.() -> Unit
) {
    val colors = CampusTheme.colors
    Surface(
        modifier = modifier.fillMaxWidth(),
        shape = RoundedCornerShape(9.dp),
        color = if (muted) colors.muted else colors.background,
        border = BorderStroke(1.dp, colors.border)
    ) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
            content = content
        )
    }
}

@Composable
fun CampusField(
    label: String,
    value: String,
    onValueChange: (String) -> Unit,
    modifier: Modifier = Modifier,
    placeholder: String = "",
    description: String? = null,
    error: String? = null,
    warning: String? = null,
    keyboardType: KeyboardType = KeyboardType.Text
) {
    val colors = CampusTheme.colors
    var focused by remember { mutableStateOf(false) }
    val borderColor = when {
        !error.isNullOrBlank() -> colors.destructive
        focused -> colors.ringBorder
        else -> colors.inputBorder
    }

    Column(modifier = modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(4.dp)) {
        Text(
            text = label,
            style = MaterialTheme.typography.labelMedium,
            color = colors.foreground
        )
        Box(
            modifier = Modifier
                .fillMaxWidth()
                .defaultMinSize(minHeight = 48.dp)
                .clip(RoundedCornerShape(6.dp))
                .background(colors.background)
                .border(
                    width = if (focused) 1.5.dp else 1.dp,
                    color = borderColor,
                    shape = RoundedCornerShape(6.dp)
                )
                .padding(horizontal = 12.dp, vertical = 12.dp),
            contentAlignment = Alignment.CenterStart
        ) {
            BasicTextField(
                value = value,
                onValueChange = onValueChange,
                singleLine = true,
                textStyle = MaterialTheme.typography.bodyMedium.copy(color = colors.foreground),
                cursorBrush = SolidColor(colors.foreground),
                keyboardOptions = KeyboardOptions(keyboardType = keyboardType),
                modifier = Modifier
                    .fillMaxWidth()
                    .onFocusChanged { focused = it.isFocused },
                decorationBox = { inner ->
                    if (value.isEmpty() && placeholder.isNotEmpty()) {
                        Text(
                            text = placeholder,
                            style = MaterialTheme.typography.bodyMedium,
                            color = colors.mutedForeground
                        )
                    }
                    inner()
                }
            )
        }
        if (!description.isNullOrBlank()) {
            Text(
                text = description,
                style = MaterialTheme.typography.labelMedium.copy(fontWeight = FontWeight.Normal),
                color = colors.mutedForeground
            )
        }
        if (!warning.isNullOrBlank()) {
            Text(
                text = warning,
                style = MaterialTheme.typography.labelMedium.copy(fontWeight = FontWeight.Normal),
                color = colors.warning
            )
        }
        if (!error.isNullOrBlank()) {
            Text(
                text = error,
                style = MaterialTheme.typography.labelMedium.copy(fontWeight = FontWeight.Normal),
                color = colors.destructive
            )
        }
    }
}

@Composable
fun CampusBadge(
    text: String,
    modifier: Modifier = Modifier,
    tone: CampusBadgeTone = CampusBadgeTone.NEUTRAL
) {
    val colors = CampusTheme.colors
    val (bg, fg, border) = when (tone) {
        CampusBadgeTone.NEUTRAL -> Triple(colors.muted, colors.foreground, colors.border)
        CampusBadgeTone.SUCCESS -> Triple(colors.background, colors.success, colors.success)
        CampusBadgeTone.WARNING -> Triple(colors.background, colors.warning, colors.warning)
        CampusBadgeTone.INFO -> Triple(colors.background, colors.info, colors.info)
        CampusBadgeTone.DESTRUCTIVE -> Triple(
            colors.destructiveSubtleBg,
            colors.destructive,
            colors.destructiveSubtleBorder
        )
    }

    Surface(
        modifier = modifier,
        shape = RoundedCornerShape(6.dp),
        color = bg,
        border = BorderStroke(1.dp, border)
    ) {
        Text(
            text = text,
            style = MaterialTheme.typography.labelMedium,
            color = fg,
            modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp)
        )
    }
}

@Composable
fun CampusSeparator(modifier: Modifier = Modifier) {
    HorizontalDivider(modifier = modifier, thickness = 1.dp, color = CampusTheme.colors.border)
}

@Composable
fun CampusLoadingState(message: String, modifier: Modifier = Modifier) {
    val colors = CampusTheme.colors
    CampusCard(modifier = modifier, muted = true) {
        Row(
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            CircularProgressIndicator(
                modifier = Modifier.size(18.dp),
                strokeWidth = 2.dp,
                color = colors.primary
            )
            Text(
                text = message,
                style = MaterialTheme.typography.bodyMedium,
                color = colors.mutedForeground
            )
        }
    }
}

@Composable
fun CampusErrorCard(
    message: String,
    modifier: Modifier = Modifier,
    onRetry: (() -> Unit)? = null
) {
    val colors = CampusTheme.colors
    Surface(
        modifier = modifier.fillMaxWidth(),
        shape = RoundedCornerShape(6.dp),
        color = colors.destructiveSubtleBg,
        border = BorderStroke(1.dp, colors.destructiveSubtleBorder)
    ) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp)
        ) {
            Text(
                text = message,
                style = MaterialTheme.typography.bodyMedium,
                color = colors.destructive
            )
            if (onRetry != null) {
                CampusButton(
                    text = "Retry",
                    onClick = onRetry,
                    variant = CampusButtonVariant.OUTLINE
                )
            }
        }
    }
}

@Composable
fun CampusKeyValueRow(label: String, value: String, monospace: Boolean = true) {
    val colors = CampusTheme.colors
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically
    ) {
        Text(
            text = label,
            style = MaterialTheme.typography.bodyMedium,
            color = colors.mutedForeground
        )
        Spacer(modifier = Modifier.height(4.dp))
        Text(
            text = value,
            style = if (monospace) MaterialTheme.typography.bodySmall else MaterialTheme.typography.bodyMedium,
            color = colors.foreground
        )
    }
}

fun statusTone(status: String): CampusBadgeTone = when (status.lowercase()) {
    "approved", "issued", "active", "completed", "enrolled" -> CampusBadgeTone.SUCCESS
    "action_required", "pending_activation", "high" -> CampusBadgeTone.WARNING
    "rejected", "suspended", "locked", "urgent" -> CampusBadgeTone.DESTRUCTIVE
    "submitted", "in_review" -> CampusBadgeTone.INFO
    else -> CampusBadgeTone.NEUTRAL
}

@Composable
fun CampusPasswordField(
    label: String,
    value: String,
    onValueChange: (String) -> Unit,
    modifier: Modifier = Modifier,
    placeholder: String = "Enter password",
    error: String? = null,
    imeAction: ImeAction = ImeAction.Done,
    onImeAction: () -> Unit = {}
) {
    val colors = CampusTheme.colors
    var focused by remember { mutableStateOf(false) }
    var visible by remember { mutableStateOf(false) }
    val borderColor = when {
        !error.isNullOrBlank() -> colors.destructive
        focused -> colors.ringBorder
        else -> colors.inputBorder
    }

    Column(modifier = modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(4.dp)) {
        Text(text = label, style = MaterialTheme.typography.labelMedium, color = colors.foreground)
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .defaultMinSize(minHeight = 48.dp)
                .clip(RoundedCornerShape(6.dp))
                .background(colors.background)
                .border(
                    width = if (focused) 1.5.dp else 1.dp,
                    color = borderColor,
                    shape = RoundedCornerShape(6.dp)
                )
                .padding(start = 12.dp, end = 4.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            BasicTextField(
                value = value,
                onValueChange = onValueChange,
                singleLine = true,
                textStyle = MaterialTheme.typography.bodyMedium.copy(color = colors.foreground),
                cursorBrush = SolidColor(colors.foreground),
                visualTransformation = if (visible) VisualTransformation.None else PasswordVisualTransformation(),
                keyboardOptions = KeyboardOptions(
                    keyboardType = KeyboardType.Password,
                    imeAction = imeAction
                ),
                keyboardActions = KeyboardActions(onAny = { onImeAction() }),
                modifier = Modifier
                    .weight(1f)
                    .onFocusChanged { focused = it.isFocused },
                decorationBox = { inner ->
                    if (value.isEmpty()) {
                        Text(
                            text = placeholder,
                            style = MaterialTheme.typography.bodyMedium,
                            color = colors.mutedForeground
                        )
                    }
                    inner()
                }
            )
            IconButton(
                onClick = { visible = !visible },
                modifier = Modifier
                    .defaultMinSize(minWidth = 48.dp, minHeight = 48.dp)
                    .semantics {
                        contentDescription = if (visible) "Hide password" else "Show password"
                    }
            ) {
                Icon(
                    imageVector = if (visible) CampusIcons.EyeOff else CampusIcons.Eye,
                    contentDescription = if (visible) "Hide password" else "Show password",
                    tint = colors.mutedForeground,
                    modifier = Modifier.size(18.dp)
                )
            }
        }
        if (!error.isNullOrBlank()) {
            Text(
                text = error,
                style = MaterialTheme.typography.labelMedium.copy(fontWeight = FontWeight.Normal),
                color = colors.destructive
            )
        }
    }
}

@Composable
fun CampusTextArea(
    label: String,
    value: String,
    onValueChange: (String) -> Unit,
    modifier: Modifier = Modifier,
    placeholder: String = "",
    error: String? = null
) {
    val colors = CampusTheme.colors
    var focused by remember { mutableStateOf(false) }
    val borderColor = when {
        !error.isNullOrBlank() -> colors.destructive
        focused -> colors.ringBorder
        else -> colors.inputBorder
    }

    Column(modifier = modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(4.dp)) {
        Text(text = label, style = MaterialTheme.typography.labelMedium, color = colors.foreground)
        Box(
            modifier = Modifier
                .fillMaxWidth()
                .defaultMinSize(minHeight = 96.dp)
                .clip(RoundedCornerShape(6.dp))
                .background(colors.background)
                .border(
                    width = if (focused) 1.5.dp else 1.dp,
                    color = borderColor,
                    shape = RoundedCornerShape(6.dp)
                )
                .padding(12.dp)
        ) {
            BasicTextField(
                value = value,
                onValueChange = onValueChange,
                singleLine = false,
                textStyle = MaterialTheme.typography.bodyMedium.copy(color = colors.foreground),
                cursorBrush = SolidColor(colors.foreground),
                modifier = Modifier
                    .fillMaxWidth()
                    .onFocusChanged { focused = it.isFocused },
                decorationBox = { inner ->
                    if (value.isEmpty() && placeholder.isNotEmpty()) {
                        Text(
                            text = placeholder,
                            style = MaterialTheme.typography.bodyMedium,
                            color = colors.mutedForeground
                        )
                    }
                    inner()
                }
            )
        }
        if (!error.isNullOrBlank()) {
            Text(
                text = error,
                style = MaterialTheme.typography.labelMedium.copy(fontWeight = FontWeight.Normal),
                color = colors.destructive
            )
        }
    }
}

@Composable
fun CampusEmptyState(
    title: String,
    description: String,
    modifier: Modifier = Modifier,
    actionText: String? = null,
    onAction: (() -> Unit)? = null
) {
    val colors = CampusTheme.colors
    CampusCard(modifier = modifier, muted = true) {
        Text(text = title, style = MaterialTheme.typography.titleMedium, color = colors.foreground)
        Text(text = description, style = MaterialTheme.typography.bodyMedium, color = colors.mutedForeground)
        if (!actionText.isNullOrBlank() && onAction != null) {
            CampusButton(text = actionText, onClick = onAction, variant = CampusButtonVariant.OUTLINE)
        }
    }
}

@Composable
fun CampusOfflineBanner(
    serverUrl: String,
    onRetry: (() -> Unit)? = null
) {
    val colors = CampusTheme.colors
    Surface(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(6.dp),
        color = colors.muted,
        border = BorderStroke(1.dp, colors.warning)
    ) {
        Row(
            modifier = Modifier.padding(12.dp),
            horizontalArrangement = Arrangement.spacedBy(12.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            Column(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                Text(
                    text = "Offline / LAN Unreachable",
                    style = MaterialTheme.typography.labelMedium.copy(fontWeight = FontWeight.SemiBold),
                    color = colors.warning
                )
                Text(
                    text = "Check university Wi-Fi connection to ${serverUrl.ifBlank { "configured server" }}.",
                    style = MaterialTheme.typography.labelMedium.copy(fontWeight = FontWeight.Normal),
                    color = colors.mutedForeground
                )
            }
            if (onRetry != null) {
                CampusButton(text = "Retry", onClick = onRetry, variant = CampusButtonVariant.OUTLINE)
            }
        }
    }
}

@Composable
fun CampusTopBar(
    title: String,
    subtitle: String? = null,
    onBack: (() -> Unit)? = null,
    trailing: (@Composable () -> Unit)? = null
) {
    val colors = CampusTheme.colors
    Column(modifier = Modifier.fillMaxWidth().background(colors.background)) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 16.dp, vertical = 12.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(10.dp)
        ) {
            if (onBack != null) {
                IconButton(
                    onClick = onBack,
                    modifier = Modifier.defaultMinSize(minWidth = 48.dp, minHeight = 48.dp)
                ) {
                    Icon(
                        imageVector = CampusIcons.ArrowBack,
                        contentDescription = "Back",
                        tint = colors.foreground,
                        modifier = Modifier.size(20.dp)
                    )
                }
            }
            Column(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                Text(text = title, style = MaterialTheme.typography.titleLarge, color = colors.foreground)
                if (!subtitle.isNullOrBlank()) {
                    Text(text = subtitle, style = MaterialTheme.typography.labelMedium, color = colors.mutedForeground)
                }
            }
            if (trailing != null) {
                trailing()
            }
        }
        CampusSeparator()
    }
}

@Composable
fun CampusMetricCard(
    label: String,
    value: String,
    modifier: Modifier = Modifier
) {
    val colors = CampusTheme.colors
    CampusCard(modifier = modifier) {
        Text(text = label, style = MaterialTheme.typography.labelMedium, color = colors.mutedForeground)
        Text(
            text = value,
            style = MaterialTheme.typography.titleLarge.copy(fontWeight = FontWeight.Bold),
            color = colors.foreground
        )
    }
}

@Composable
fun CampusFilterChip(
    text: String,
    selected: Boolean,
    onClick: () -> Unit,
    modifier: Modifier = Modifier
) {
    val colors = CampusTheme.colors
    val shape = RoundedCornerShape(6.dp)
    Surface(
        modifier = modifier
            .defaultMinSize(minHeight = 48.dp)
            .clip(shape)
            .clickable(role = Role.Tab, onClick = onClick),
        shape = shape,
        color = if (selected) colors.primary else colors.background,
        contentColor = if (selected) colors.primaryForeground else colors.foreground,
        border = BorderStroke(1.dp, if (selected) colors.primary else colors.border)
    ) {
        Box(
            modifier = Modifier.padding(horizontal = 12.dp, vertical = 8.dp),
            contentAlignment = Alignment.Center
        ) {
            Text(
                text = text,
                style = MaterialTheme.typography.labelMedium.copy(fontWeight = FontWeight.Medium)
            )
        }
    }
}

@Composable
fun CampusDialog(
    onDismissRequest: () -> Unit,
    title: String,
    confirmButton: @Composable () -> Unit,
    dismissButton: (@Composable () -> Unit)? = null,
    content: @Composable ColumnScope.() -> Unit
) {
    val colors = CampusTheme.colors
    Dialog(onDismissRequest = onDismissRequest) {
        Surface(
            modifier = Modifier.fillMaxWidth(),
            shape = RoundedCornerShape(9.dp),
            color = colors.background,
            border = BorderStroke(1.dp, colors.border)
        ) {
            Column(
                modifier = Modifier.padding(20.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                Text(
                    text = title,
                    style = MaterialTheme.typography.titleMedium,
                    color = colors.foreground
                )
                CampusSeparator()
                content()
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(10.dp, Alignment.End),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    if (dismissButton != null) {
                        dismissButton()
                    }
                    confirmButton()
                }
            }
        }
    }
}
