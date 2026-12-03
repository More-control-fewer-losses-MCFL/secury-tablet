import 'dart:convert';

import 'package:flutter/material.dart';

import '../../core/network/api_exception.dart';
import '../../core/theme/app_theme.dart';
import '../../core/utils/csv_download.dart';
import '../../core/utils/csv_picker.dart';
import '../../models/professor_admin.dart';
import '../../services/system_api.dart';
import '../../widgets/common_widgets.dart';

const _header = 'registration,name,badge_uid,active';
const _pageSize = 20;

class ProfessorCsvDialog extends StatefulWidget {
  const ProfessorCsvDialog({required this.api, super.key});

  final SystemApi api;

  @override
  State<ProfessorCsvDialog> createState() => _ProfessorCsvDialogState();
}

class _ProfessorCsvDialogState extends State<ProfessorCsvDialog> {
  final _paste = TextEditingController();
  String? _filename;
  String? _csv;
  ProfessorCsvPreview? _preview;
  String? _action;
  bool _busy = false;
  bool _pasteOpen = !supportsCsvPicker;
  bool _confirmed = false;
  String? _error;
  int _offset = 0;

  @override
  void dispose() {
    _paste.dispose();
    super.dispose();
  }

  Future<void> _pick() async {
    setState(() => _busy = true);
    try {
      final picked = await pickCsv();
      if (!mounted || picked == null) return;
      setState(() {
        _filename = picked.name;
        _pasteOpen = false;
        _csv = picked.text;
        _preview = null;
        _error = null;
      });
      await _review();
    } on FormatException {
      if (mounted) {
        setState(
          () => _error = 'Escolha um arquivo CSV em UTF-8 de até 256 KiB.',
        );
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _review() async {
    final csv = _pasteOpen ? _paste.text : _csv;
    if (csv == null ||
        csv.trim().isEmpty ||
        utf8.encode(csv).length > 256 * 1024) {
      setState(() => _error = 'Informe um CSV em UTF-8 de até 256 KiB.');
      return;
    }
    setState(() {
      _error = null;
      _preview = null;
      _busy = true;
      _confirmed = false;
      _offset = 0;
    });
    try {
      final preview = await widget.api.previewProfessorCsv(csv);
      if (mounted) {
        setState(() {
          _csv = csv;
          _preview = preview;
          _action = preview.errors > 0 ? 'error' : null;
        });
      }
    } on ApiException catch (error) {
      if (mounted) setState(() => _error = error.message);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _apply(ProfessorCsvPreview preview) async {
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final result = await widget.api.applyProfessorCsv(
        csv: _csv!,
        token: preview.token!,
        confirmSensitive: _confirmed,
      );
      if (mounted) Navigator.of(context).pop(result);
    } on ApiException catch (error) {
      if (mounted) {
        setState(() {
          if (error.statusCode == 409) {
            _preview = null;
            _error = 'Os cadastros mudaram ou houve um conflito. Gere uma nova prévia.';
          } else {
            _error = error.message;
          }
        });
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final preview = _preview;
    final sensitive =
        preview?.rows.any((row) => row.requiresConfirmation) ?? false;
    final hasChanges =
        preview != null &&
        (preview.counts.created + preview.counts.updated > 0);
    final canApply =
        !_busy &&
        preview?.token != null &&
        hasChanges &&
        (!sensitive || _confirmed);

    return PopScope(
      canPop: !_busy,
      child: AlertDialog(
        scrollable: true,
        title: const Text('Importar professores'),
        content: SizedBox(
          width: 680,
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              const Text('Use um CSV exportado de uma planilha privada.'),
              const SizedBox(height: AppSpacing.xs),
              const SelectableText(_header),
              const SizedBox(height: AppSpacing.sm),
              Wrap(
                spacing: AppSpacing.sm,
                runSpacing: AppSpacing.sm,
                children: [
                  if (supportsCsvPicker) ...[
                    OutlinedButton.icon(
                      onPressed: _busy ? null : _pick,
                      icon: const Icon(Icons.upload_file_outlined),
                      label: const Text('Selecionar CSV'),
                    ),
                    TextButton(
                      onPressed: _busy
                          ? null
                          : () => downloadCsv(
                              '$_header\r\n',
                              'modelo-professores.csv',
                            ),
                      child: const Text('Baixar modelo'),
                    ),
                    if (!_pasteOpen)
                      TextButton(
                        onPressed: _busy
                            ? null
                            : () => setState(() {
                                _pasteOpen = true;
                                _preview = null;
                                _filename = null;
                                _error = null;
                              }),
                        child: const Text('Colar conteúdo'),
                      ),
                  ],
                ],
              ),
              if (_filename case final filename?)
                Padding(
                  padding: const EdgeInsets.only(bottom: AppSpacing.sm),
                  child: Text(filename, overflow: TextOverflow.ellipsis),
                ),
              if (_pasteOpen)
                TextField(
                  controller: _paste,
                  enabled: !_busy,
                  autocorrect: false,
                  enableSuggestions: false,
                  minLines: 3,
                  maxLines: 5,
                  decoration: const InputDecoration(
                    labelText: 'Conteúdo do CSV',
                  ),
                  onChanged: (_) {
                    if (_preview != null) setState(() => _preview = null);
                  },
                ),
              if (_busy) const LinearProgressIndicator(),
              if (_error case final error?) InlineNotice(message: error),
              if (preview != null) ...[
                const SizedBox(height: AppSpacing.md),
                _buildReview(preview),
                if (preview.errors > 0)
                  const InlineNotice(
                    message: 'Corrija as linhas com erro e gere outra prévia.',
                  ),
                if (sensitive && preview.errors == 0)
                  CheckboxListTile(
                    contentPadding: EdgeInsets.zero,
                    controlAffinity: ListTileControlAffinity.leading,
                    title: const Text(
                      'Confirmo as trocas de crachá e as desativações indicadas.',
                    ),
                    value: _confirmed,
                    onChanged: _busy
                        ? null
                        : (value) => setState(() => _confirmed = value == true),
                  ),
              ],
            ],
          ),
        ),
        actions: [
          TextButton(
            onPressed: _busy ? null : () => Navigator.of(context).pop(),
            child: const Text('Cancelar'),
          ),
          if (_pasteOpen || (_csv != null && preview == null))
            OutlinedButton(
              onPressed: _busy ? null : _review,
              child: const Text('Gerar prévia'),
            ),
          if (preview != null)
            FilledButton(
              onPressed: canApply ? () => _apply(preview) : null,
              child: const Text('Gravar no MySQL'),
            ),
        ],
      ),
    );
  }

  Widget _buildReview(ProfessorCsvPreview preview) {
    final rows = preview.rows
        .where((row) => _action == null || row.action == _action)
        .toList();
    final filters = [
      (null, 'Todas (${preview.rows.length})'),
      ('create', 'Inclusões (${preview.counts.created})'),
      ('update', 'Alterações (${preview.counts.updated})'),
      ('unchanged', 'Sem mudança (${preview.counts.unchanged})'),
      ('error', 'Erros (${preview.errors})'),
    ];
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        const SectionTitle('Revisão das linhas'),
        const Text('A gravação acontece ao clicar em Gravar no MySQL.'),
        const SizedBox(height: AppSpacing.sm),
        Wrap(
          spacing: AppSpacing.xs,
          children: [
            for (final filter in filters)
              ChoiceChip(
                key: ValueKey('csv-filter-${filter.$1 ?? 'all'}'),
                label: Text(filter.$2),
                selected: _action == filter.$1,
                onSelected: _busy
                    ? null
                    : (selected) {
                        if (selected) {
                          setState(() {
                            _action = filter.$1;
                            _offset = 0;
                          });
                        }
                      },
              ),
          ],
        ),
        if (rows.isEmpty) const Text('Nenhuma linha neste filtro.'),
        for (final row in rows.skip(_offset).take(_pageSize))
          _ReviewRow(row: row),
        if (rows.length > _pageSize)
          Wrap(
            children: [
              TextButton(
                onPressed: _offset == 0
                    ? null
                    : () => setState(() => _offset -= _pageSize),
                child: const Text('Linhas anteriores'),
              ),
              TextButton(
                onPressed: _offset + _pageSize >= rows.length
                    ? null
                    : () => setState(() => _offset += _pageSize),
                child: const Text('Próximas linhas'),
              ),
            ],
          ),
      ],
    );
  }
}

class _ReviewRow extends StatelessWidget {
  const _ReviewRow({required this.row});

  final ProfessorCsvRow row;

  String _status(bool active) => active ? 'Ativo' : 'Inativo';

  @override
  Widget build(BuildContext context) {
    final label = switch (row.action) {
      'create' => 'Inclusão',
      'update' => 'Alteração',
      'unchanged' => 'Sem mudança',
      _ => 'Erro',
    };
    final before = row.before;
    final after = row.after;
    return Padding(
      padding: const EdgeInsets.only(top: AppSpacing.sm),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Divider(height: AppSpacing.md),
          Text(
            'Linha ${row.line} · $label',
            style: Theme.of(context).textTheme.labelLarge,
          ),
          if (row.message case final message?) Text(message),
          if (after != null) ...[
            Text('${after.registration} · ${after.name}'),
            if (before == null)
              Text('Crachá ${after.maskedBadge} · ${_status(after.active)}'),
            if (before != null && row.changedFields.contains('name'))
              Text('Nome: ${before.name} → ${after.name}'),
            if (before != null && row.changedFields.contains('badge_uid'))
              Text(
                'Troca de crachá: ${before.maskedBadge} → ${after.maskedBadge}',
              ),
            if (before != null && row.changedFields.contains('active'))
              Text(
                'Situação: ${_status(before.active)} → ${_status(after.active)}',
              ),
            if (row.pendingTablets > 0)
              Text('Devolução pendente de ${row.pendingTablets} tablet(s).'),
          ],
        ],
      ),
    );
  }
}
