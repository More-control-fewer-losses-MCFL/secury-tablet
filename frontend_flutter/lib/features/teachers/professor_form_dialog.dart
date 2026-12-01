import 'package:flutter/material.dart';

import '../../core/network/api_exception.dart';
import '../../core/theme/app_theme.dart';
import '../../models/system_models.dart';
import '../../services/system_api.dart';
import '../../widgets/common_widgets.dart';

class ProfessorFormDialog extends StatefulWidget {
  const ProfessorFormDialog({required this.api, this.professor, super.key});

  final SystemApi api;
  final Professor? professor;

  @override
  State<ProfessorFormDialog> createState() => _ProfessorFormDialogState();
}

class _ProfessorFormDialogState extends State<ProfessorFormDialog> {
  final _form = GlobalKey<FormState>();
  late final _name = TextEditingController(text: widget.professor?.name);
  late final _registration = TextEditingController(
    text: widget.professor?.registration,
  );
  final _badge = TextEditingController();
  late bool _active = widget.professor?.active ?? true;
  bool _saving = false;
  String? _error;

  @override
  void dispose() {
    _name.dispose();
    _registration.dispose();
    _badge.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    if (_saving || !_form.currentState!.validate()) return;
    setState(() {
      _saving = true;
      _error = null;
    });
    try {
      final badge = _badge.text.trim();
      final saved = await widget.api.saveProfessor(
        id: widget.professor?.id,
        name: _name.text.trim(),
        registration: _registration.text.trim(),
        badgeUid: badge.isEmpty ? null : badge,
        active: _active,
      );
      if (mounted) Navigator.of(context).pop(saved);
    } on ApiException catch (exception) {
      if (mounted) setState(() => _error = exception.message);
    } on FormatException {
      if (mounted) {
        setState(() => _error = 'Não foi possível confirmar o cadastro.');
      }
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final editing = widget.professor != null;
    return PopScope(
      canPop: !_saving,
      child: AlertDialog(
        scrollable: true,
        title: Text(editing ? 'Editar professor' : 'Cadastrar professor'),
        content: SizedBox(
          width: 400,
          child: Form(
            key: _form,
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                TextFormField(
                  controller: _name,
                  enabled: !_saving,
                  textInputAction: TextInputAction.next,
                  maxLength: 120,
                  decoration: const InputDecoration(
                    labelText: 'Nome',
                    counterText: '',
                  ),
                  validator: (value) =>
                      value!.trim().isEmpty ? 'Informe o nome.' : null,
                ),
                const SizedBox(height: AppSpacing.sm),
                TextFormField(
                  controller: _registration,
                  enabled: !_saving,
                  textInputAction: TextInputAction.next,
                  maxLength: 30,
                  decoration: const InputDecoration(
                    labelText: 'Matrícula',
                    counterText: '',
                  ),
                  validator: (value) =>
                      value!.trim().isEmpty ? 'Informe a matrícula.' : null,
                ),
                const SizedBox(height: AppSpacing.sm),
                TextFormField(
                  controller: _badge,
                  enabled: !_saving,
                  autocorrect: false,
                  enableSuggestions: false,
                  decoration: InputDecoration(
                    labelText: editing ? 'Novo UID do crachá' : 'UID do crachá',
                    helperText: editing
                        ? 'Em branco, mantém o crachá atual.'
                        : null,
                  ),
                  validator: (value) {
                    final uid = value!.trim();
                    if (editing && uid.isEmpty) return null;
                    final normalized = uid.replaceAll(RegExp(r'[\s:\-]'), '');
                    return RegExp(r'^[0-9a-fA-F]{4,32}$').hasMatch(normalized)
                        ? null
                        : 'Informe um UID hexadecimal de 4 a 32 caracteres.';
                  },
                ),
                const SizedBox(height: AppSpacing.sm),
                SwitchListTile(
                  contentPadding: EdgeInsets.zero,
                  title: const Text('Cadastro ativo'),
                  value: _active,
                  onChanged: _saving
                      ? null
                      : (value) => setState(() => _active = value),
                ),
                if (_error case final message?) InlineNotice(message: message),
              ],
            ),
          ),
        ),
        actions: [
          TextButton(
            onPressed: _saving ? null : () => Navigator.of(context).pop(),
            child: const Text('Cancelar'),
          ),
          FilledButton(
            onPressed: _saving ? null : _save,
            child: Text(_saving ? 'Salvando…' : 'Salvar cadastro'),
          ),
        ],
      ),
    );
  }
}
