import 'package:flutter/material.dart';

import '../../core/network/api_exception.dart';
import '../../core/theme/app_theme.dart';
import '../../services/system_api.dart';

class ProfessorBadgeField extends StatefulWidget {
  const ProfessorBadgeField({
    required this.api,
    required this.controller,
    required this.label,
    required this.enabled,
    this.autofocus = false,
    super.key,
  });

  final SystemApi api;
  final TextEditingController controller;
  final String label;
  final bool enabled;
  final bool autofocus;

  @override
  State<ProfessorBadgeField> createState() => _ProfessorBadgeFieldState();
}

class _ProfessorBadgeFieldState extends State<ProfessorBadgeField> {
  bool _loading = false;
  String? _error;

  Future<void> _fetchLatest() async {
    if (_loading) return;
    final initialText = widget.controller.text;
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final uid = await widget.api.latestSheetBadgeUid();
      if (mounted && widget.enabled && widget.controller.text == initialText) {
        widget.controller.text = uid;
      }
    } on ApiException catch (error) {
      if (!mounted) return;
      setState(() {
        _error = switch (error.statusCode) {
          404 => 'A planilha ainda não tem leituras válidas.',
          422 => 'A última leitura da planilha tem um UID inválido para cadastro.',
          502 || 503 => 'A planilha de leituras está indisponível.',
          _ => error.message,
        };
      });
    } on FormatException {
      if (mounted) setState(() => _error = 'A planilha retornou uma leitura inválida.');
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  @override
  Widget build(BuildContext context) => Column(
    crossAxisAlignment: CrossAxisAlignment.stretch,
    children: [
      TextFormField(
        controller: widget.controller,
        enabled: widget.enabled,
        autofocus: widget.autofocus,
        autocorrect: false,
        enableSuggestions: false,
        decoration: InputDecoration(labelText: widget.label),
        validator: (value) {
          final normalized = (value ?? '').replaceAll(RegExp(r'[\s:\-]'), '');
          return RegExp(r'^[0-9a-fA-F]{4,32}$').hasMatch(normalized)
              ? null
              : 'Informe um UID hexadecimal de 4 a 32 caracteres.';
        },
      ),
      Align(
        alignment: Alignment.centerLeft,
        child: TextButton.icon(
          onPressed: widget.enabled && !_loading ? _fetchLatest : null,
          icon: _loading
              ? const SizedBox.square(
                  dimension: 14,
                  child: CircularProgressIndicator(strokeWidth: 2),
                )
              : const Icon(Icons.contactless_outlined, size: 18),
          label: Text(_loading ? 'Consultando…' : 'Buscar último UID'),
        ),
      ),
      Text(
        'Preenche com a leitura mais recente da planilha. Passe o crachá no leitor e confira o UID antes de salvar.',
        style: Theme.of(context).textTheme.bodySmall,
      ),
      if (_error case final message?) ...[
        const SizedBox(height: AppSpacing.xs),
        Semantics(
          liveRegion: true,
          child: Text(
            message,
            style: TextStyle(color: Theme.of(context).colorScheme.error),
          ),
        ),
      ],
    ],
  );
}
