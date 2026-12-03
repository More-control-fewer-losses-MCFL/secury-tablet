import 'package:flutter/material.dart';

import '../../core/network/api_exception.dart';
import '../../core/theme/app_theme.dart';
import '../../models/system_models.dart';
import '../../services/system_api.dart';
import '../../widgets/common_widgets.dart';
import 'professor_badge_field.dart';

class ProfessorFormDialog extends StatefulWidget {
  const ProfessorFormDialog({
    required this.api,
    this.professor,
    this.email,
    super.key,
  });

  final SystemApi api;
  final Professor? professor;

  /// E-mail de contato já cadastrado (ao editar).
  final String? email;

  @override
  State<ProfessorFormDialog> createState() => _ProfessorFormDialogState();
}

class _ProfessorFormDialogState extends State<ProfessorFormDialog> {
  final _form = GlobalKey<FormState>();
  late final _name = TextEditingController(text: widget.professor?.name);
  late final _registration = TextEditingController(
    text: widget.professor?.registration,
  );
  late final _email = TextEditingController(text: widget.email);
  final _badge = TextEditingController();
  late bool _active = widget.professor?.active ?? true;
  bool _saving = false;
  String? _error;

  @override
  void dispose() {
    _name.dispose();
    _registration.dispose();
    _email.dispose();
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
      final existing = widget.professor;
      final saved = existing == null
          ? await widget.api.saveProfessor(
              name: _name.text.trim(),
              registration: _registration.text.trim(),
              email: _email.text.trim(),
              badgeUid: _badge.text.trim(),
              active: _active,
            )
          : (await widget.api.editProfessorProfile(
              id: existing.id,
              name: _name.text.trim(),
              registration: _registration.text.trim(),
              email: _email.text.trim().isEmpty ? null : _email.text.trim(),
            )).professor;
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

  /// Novo cadastro exige o e-mail; ao editar, quem ainda não tem pode salvar
  /// sem ele, mas o que for digitado precisa ser um e-mail válido.
  String? _validateEmail(String? value) {
    final text = value?.trim() ?? '';
    if (text.isEmpty) {
      return widget.professor == null ? 'Informe o e-mail de contato.' : null;
    }
    return RegExp(r'^[^@\s]+@[^@\s]+\.[^@\s]+$').hasMatch(text)
        ? null
        : 'Informe um e-mail válido.';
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
                  textInputAction: editing
                      ? TextInputAction.done
                      : TextInputAction.next,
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
                  key: const Key('professor-email'),
                  controller: _email,
                  enabled: !_saving,
                  keyboardType: TextInputType.emailAddress,
                  textInputAction: editing
                      ? TextInputAction.done
                      : TextInputAction.next,
                  maxLength: 254,
                  decoration: InputDecoration(
                    labelText: 'E-mail de contato',
                    helperText: 'Só para avisos do sistema. Não é o login.',
                    helperMaxLines: 2,
                    counterText: '',
                  ),
                  validator: _validateEmail,
                ),
                if (!editing) ...[
                  const SizedBox(height: AppSpacing.sm),
                  ProfessorBadgeField(
                    api: widget.api,
                    controller: _badge,
                    label: 'UID do crachá',
                    enabled: !_saving,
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
                ],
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
