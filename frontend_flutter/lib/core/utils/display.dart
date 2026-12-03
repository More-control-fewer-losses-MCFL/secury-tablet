import 'package:flutter/material.dart';
import 'package:intl/intl.dart';

import '../theme/app_theme.dart';

String formatDateTime(DateTime dateTime) =>
    DateFormat('dd/MM/yyyy HH:mm').format(dateTime.toLocal());

/// Só o dia, para datas sem horário (ex.: devolução prevista da manutenção).
String formatDate(DateTime date) => DateFormat('dd/MM/yyyy').format(date);

/// Lê "dd/mm/aaaa" digitado pelo usuário; devolve null se não for uma data real.
DateTime? parseDate(String text) {
  final value = text.trim();
  if (!RegExp(r'^\d{2}/\d{2}/\d{4}$').hasMatch(value)) return null;
  try {
    return DateFormat('dd/MM/yyyy').parseStrict(value);
  } on FormatException {
    return null;
  }
}

/// Formato que a API espera para datas sem horário (aaaa-mm-dd).
String isoDate(DateTime date) => DateFormat('yyyy-MM-dd').format(date);

String formatTime(DateTime dateTime) =>
    DateFormat('HH:mm').format(dateTime.toLocal());

String tabletStatusLabel(String status) => switch (status) {
  'AVAILABLE' => 'Disponível',
  'CHECKED_OUT' => 'Emprestado',
  'MAINTENANCE' => 'Manutenção',
  _ => status,
};

String sessionStatusLabel(String status) => switch (status) {
  'PENDING' => 'Pendente',
  'UNLOCKED' => 'Destravado',
  'OPEN' => 'Em andamento',
  'DIVERGENT' => 'Divergente',
  'COMPLETED' => 'Concluído',
  'CANCELLED' => 'Cancelado',
  'FAILED' => 'Falhou',
  _ => status,
};

Color sessionStatusColor(String status) => switch (status) {
  'COMPLETED' => AppTheme.success,
  'DIVERGENT' || 'PENDING' => AppTheme.warning,
  'CANCELLED' || 'FAILED' => AppTheme.danger,
  _ => AppTheme.blue,
};

Color tabletStatusColor(String status) => switch (status) {
  'AVAILABLE' => AppTheme.success,
  'CHECKED_OUT' => AppTheme.blue,
  'MAINTENANCE' => AppTheme.warning,
  _ => AppTheme.muted,
};
