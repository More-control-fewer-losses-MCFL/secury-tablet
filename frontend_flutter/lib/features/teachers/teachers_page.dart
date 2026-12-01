import 'package:flutter/material.dart';

import '../../core/network/api_exception.dart';
import '../../core/theme/app_theme.dart';
import '../../models/system_models.dart';
import '../../services/app_controller.dart';
import '../../widgets/common_widgets.dart';
import 'professor_credentials_dialog.dart';
import 'professor_form_dialog.dart';

class TeachersPage extends StatefulWidget {
  const TeachersPage({required this.controller, super.key});
  final AppController controller;

  @override
  State<TeachersPage> createState() => _TeachersPageState();
}

class _TeachersPageState extends State<TeachersPage> {
  final badgeController = TextEditingController();
  Professor? professor;
  bool loading = false;
  String? error;

  @override
  void dispose() {
    badgeController.dispose();
    super.dispose();
  }

  Future<void> _lookup() async {
    if (loading) return;
    setState(() {
      loading = true;
      error = null;
      professor = null;
    });
    try {
      final found = await widget.controller.api.lookupProfessor(
        badgeController.text,
      );
      if (mounted) setState(() => professor = found);
    } on ApiException catch (exception) {
      if (mounted) setState(() => error = exception.message);
    } on FormatException catch (exception) {
      if (mounted) setState(() => error = exception.message);
    } finally {
      if (mounted) setState(() => loading = false);
    }
  }

  Future<void> _openForm({Professor? existing}) async {
    final saved = await showDialog<Professor>(
      context: context,
      builder: (context) => ProfessorFormDialog(
        api: widget.controller.api,
        professor: existing,
      ),
    );
    if (saved == null || !mounted) return;
    setState(() {
      if (existing == null) badgeController.clear();
      professor = saved;
      error = null;
    });
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: Text(
          existing == null ? 'Professor cadastrado.' : 'Cadastro atualizado.',
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) => Column(
    crossAxisAlignment: CrossAxisAlignment.start,
    children: [
      const PageHeading(
        'Professores',
        'Cadastre professores, vincule crachás e gerencie o acesso.',
      ),
      if (error != null) ...[
        InlineNotice(message: error!),
        const SizedBox(height: AppSpacing.md),
      ],
      SectionCard(
        padding: const EdgeInsets.all(AppSpacing.lg),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const SectionTitle('Localizar cadastro'),
            const SizedBox(height: AppSpacing.xs),
            Text(
              'Leia o crachá ou informe o UID para consultar o professor.',
              style: Theme.of(context).textTheme.bodyMedium
                  ?.copyWith(color: AppTheme.muted),
            ),
            const SizedBox(height: AppSpacing.lg),
            LayoutBuilder(
              builder: (context, constraints) {
                final field = TextField(
                  controller: badgeController,
                  enabled: !loading,
                  autocorrect: false,
                  enableSuggestions: false,
                  onSubmitted: (_) => _lookup(),
                  textInputAction: TextInputAction.search,
                  decoration: const InputDecoration(
                    labelText: 'UID do crachá',
                    prefixIcon: Icon(Icons.contactless_outlined),
                  ),
                );
                final button = FilledButton.icon(
                  onPressed: loading ? null : _lookup,
                  icon: const Icon(Icons.search_outlined),
                  label: Text(loading ? 'Consultando…' : 'Consultar'),
                );
                final stack =
                    constraints.maxWidth < 560 ||
                    MediaQuery.textScalerOf(context).scale(1) > 1.25;
                return stack
                    ? Column(
                        crossAxisAlignment: CrossAxisAlignment.stretch,
                        children: [
                          field,
                          const SizedBox(height: AppSpacing.sm),
                          button,
                        ],
                      )
                    : Row(
                        children: [
                          Expanded(child: field),
                          const SizedBox(width: AppSpacing.sm),
                          button,
                        ],
                      );
              },
            ),
            if (professor != null) ...[
              const Divider(height: AppSpacing.xl),
              Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  CircleAvatar(
                    backgroundColor: Theme.of(context)
                        .colorScheme
                        .primaryContainer,
                    child: Icon(
                      Icons.person_outline,
                      color: Theme.of(context).colorScheme.primary,
                    ),
                  ),
                  const SizedBox(width: AppSpacing.sm),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          professor!.name,
                          style: Theme.of(context).textTheme.titleMedium,
                        ),
                        Text(
                          'Matrícula ${professor!.registration}',
                          style: Theme.of(context).textTheme.bodySmall,
                        ),
                      ],
                    ),
                  ),
                ],
              ),
              const SizedBox(height: AppSpacing.sm),
              StatusPill(
                professor!.active ? 'Cadastro ativo' : 'Cadastro inativo',
                color: professor!.active ? AppTheme.success : AppTheme.warning,
              ),
              const SizedBox(height: AppSpacing.md),
              OutlinedButton.icon(
                onPressed: loading
                    ? null
                    : () => _openForm(existing: professor),
                icon: const Icon(Icons.edit_outlined),
                label: const Text('Editar cadastro'),
              ),
              const SizedBox(height: AppSpacing.sm),
              OutlinedButton.icon(
                onPressed: loading
                    ? null
                    : () async {
                        final value = await showDialog<String>(
                          context: context,
                          builder: (context) => ProfessorCredentialsDialog(
                            professor: professor!,
                            api: widget.controller.api,
                          ),
                        );
                        if (value != null && context.mounted) {
                          ScaffoldMessenger.of(context).showSnackBar(
                            SnackBar(
                              content: Text(
                                'Acesso do professor salvo: $value',
                              ),
                            ),
                          );
                        }
                      },
                icon: const Icon(Icons.manage_accounts_outlined),
                label: const Text('Configurar usuário e senha'),
              ),
            ],
          ],
        ),
      ),
      const SizedBox(height: AppSpacing.md),
      SectionCard(
        padding: const EdgeInsets.all(AppSpacing.lg),
        child: Align(
          alignment: Alignment.centerLeft,
          child: FilledButton.icon(
            onPressed: loading ? null : () => _openForm(),
            icon: const Icon(Icons.person_add_alt_outlined),
            label: const Text('Cadastrar professor'),
          ),
        ),
      ),
    ],
  );
}
