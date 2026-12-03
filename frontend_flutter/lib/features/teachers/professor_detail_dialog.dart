import 'package:flutter/material.dart';

import '../../core/network/api_exception.dart';
import '../../core/theme/app_theme.dart';
import '../../models/professor_admin.dart';
import '../../models/system_models.dart';
import '../../services/system_api.dart';
import '../../widgets/common_widgets.dart';
import 'professor_badge_field.dart';
import 'professor_credentials_dialog.dart';
import 'professor_form_dialog.dart';

class ProfessorDetailDialog extends StatefulWidget {
  const ProfessorDetailDialog({required this.api, required this.id, super.key});

  final SystemApi api;
  final int id;

  @override
  State<ProfessorDetailDialog> createState() => _ProfessorDetailDialogState();
}

class _ProfessorDetailDialogState extends State<ProfessorDetailDialog> {
  AdminProfessor? _record;
  bool _busy = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    _refresh();
  }

  Future<void> _refresh() => _run(() => widget.api.professorDetail(widget.id));

  Future<void> _run(Future<AdminProfessor> Function() action) async {
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final updated = await action();
      if (mounted) setState(() => _record = updated);
    } on ApiException catch (error) {
      if (mounted) setState(() => _error = error.message);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _edit(Professor professor) async {
    final saved = await showDialog<Professor>(
      context: context,
      builder: (_) =>
          ProfessorFormDialog(api: widget.api, professor: professor),
    );
    if (mounted && saved != null) await _refresh();
  }

  Future<void> _credentials(AdminProfessor record) async {
    final saved = await showDialog<String>(
      context: context,
      builder: (_) => ProfessorCredentialsDialog(
        api: widget.api,
        professor: record.professor,
        currentUsername: record.username,
      ),
    );
    if (mounted && saved != null) await _refresh();
  }

  Future<void> _replaceBadge(AdminProfessor record) async {
    final updated = await showDialog<AdminProfessor>(
      context: context,
      barrierDismissible: false,
      builder: (_) => _BadgeDialog(api: widget.api, record: record),
    );
    if (mounted && updated != null) {
      setState(() {
        _record = updated;
        _error = null;
      });
    }
  }

  Future<void> _toggleActive(AdminProfessor record) async {
    final active = record.professor.active;
    final action = active ? 'Desativar cadastro' : 'Reativar cadastro';
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: Text(action),
        content: Text(
          active
              ? '${record.professor.name} perderá o acesso ao armário. '
                    '${record.pendingTablets > 0 ? 'Ainda há ${record.pendingTablets} tablet(s) para devolver. A administração pode acompanhar a devolução. ' : ''}'
                    'O histórico do professor será preservado.'
              : 'Restaurar o acesso ao armário para ${record.professor.name}?',
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(context).pop(false),
            child: const Text('Cancelar'),
          ),
          FilledButton(
            onPressed: () => Navigator.of(context).pop(true),
            child: Text(action),
          ),
        ],
      ),
    );
    if (mounted && confirmed == true) {
      await _run(() => widget.api.setProfessorActive(record));
    }
  }

  @override
  Widget build(BuildContext context) {
    final record = _record;
    return AlertDialog(
      scrollable: true,
      title: Text(record?.professor.name ?? 'Ficha do professor'),
      content: SizedBox(
        width: 440,
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          mainAxisSize: MainAxisSize.min,
          children: [
            if (_busy) const LinearProgressIndicator(),
            if (_error case final error?) ...[
              InlineNotice(message: error),
              TextButton(
                onPressed: _busy ? null : _refresh,
                child: const Text('Atualizar ficha'),
              ),
            ],
            if (record != null) ...[
              Text('Matrícula ${record.professor.registration}'),
              const SizedBox(height: AppSpacing.sm),
              StatusPill(
                record.professor.active ? 'Cadastro ativo' : 'Cadastro inativo',
                color: record.professor.active
                    ? AppTheme.success
                    : AppTheme.warning,
              ),
              const SizedBox(height: AppSpacing.md),
              Text('Crachá ${record.maskedBadge}'),
              Text(
                record.username == null
                    ? 'Acesso por senha ainda não configurado'
                    : 'Acesso por senha · ${record.username}',
              ),
              Text('Tablets a devolver: ${record.pendingTablets}'),
              const Divider(height: AppSpacing.xl),
              Wrap(
                spacing: AppSpacing.sm,
                runSpacing: AppSpacing.sm,
                children: [
                  OutlinedButton.icon(
                    onPressed: _busy ? null : () => _edit(record.professor),
                    icon: const Icon(Icons.edit_outlined),
                    label: const Text('Editar dados'),
                  ),
                  OutlinedButton.icon(
                    onPressed: _busy ? null : () => _replaceBadge(record),
                    icon: const Icon(Icons.contactless_outlined),
                    label: const Text('Trocar crachá'),
                  ),
                  OutlinedButton.icon(
                    onPressed: _busy ? null : () => _credentials(record),
                    icon: const Icon(Icons.manage_accounts_outlined),
                    label: const Text('Configurar acesso por senha'),
                  ),
                  TextButton(
                    onPressed: _busy ? null : () => _toggleActive(record),
                    child: Text(
                      record.professor.active
                          ? 'Desativar cadastro'
                          : 'Reativar cadastro',
                    ),
                  ),
                ],
              ),
            ],
          ],
        ),
      ),
      actions: [
        TextButton(
          onPressed: _busy ? null : () => Navigator.of(context).pop(),
          child: const Text('Fechar ficha'),
        ),
      ],
    );
  }
}

class _BadgeDialog extends StatefulWidget {
  const _BadgeDialog({required this.api, required this.record});

  final SystemApi api;
  final AdminProfessor record;

  @override
  State<_BadgeDialog> createState() => _BadgeDialogState();
}

class _BadgeDialogState extends State<_BadgeDialog> {
  final _badge = TextEditingController();
  bool _busy = false;
  String? _error;

  @override
  void dispose() {
    _badge.dispose();
    super.dispose();
  }

  Future<void> _replace() async {
    final value = _badge.text.trim();
    if (!RegExp(r'^[0-9a-fA-F]{4,32}$')
        .hasMatch(value.replaceAll(RegExp(r'[\s:\-]'), ''))) {
      setState(
        () => _error = 'Informe um UID hexadecimal de 4 a 32 caracteres.',
      );
      return;
    }
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final updated = await widget.api.replaceProfessorBadge(
        id: widget.record.professor.id,
        badge: value,
        revision: widget.record.badgeRevision!,
      );
      if (mounted) Navigator.of(context).pop(updated);
    } on ApiException catch (error) {
      if (mounted) setState(() => _error = error.message);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) => AlertDialog(
    title: const Text('Trocar crachá'),
    scrollable: true,
    content: SizedBox(
      width: 400,
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            '${widget.record.professor.name} · Crachá atual ${widget.record.maskedBadge}',
          ),
          const SizedBox(height: AppSpacing.sm),
          const Text('As sessões RFID do crachá anterior serão encerradas.'),
          const SizedBox(height: AppSpacing.md),
          ProfessorBadgeField(
            api: widget.api,
            controller: _badge,
            label: 'Novo UID do crachá',
            autofocus: true,
            enabled: !_busy,
          ),
          if (_error case final error?) InlineNotice(message: error),
        ],
      ),
    ),
    actions: [
      TextButton(
        onPressed: _busy ? null : () => Navigator.of(context).pop(),
        child: const Text('Cancelar'),
      ),
      FilledButton(
        onPressed: _busy ? null : _replace,
        child: Text(_busy ? 'Salvando…' : 'Confirmar troca'),
      ),
    ],
  );
}
