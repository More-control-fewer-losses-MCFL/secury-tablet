import 'package:flutter/material.dart';

import '../../core/network/api_exception.dart';
import '../../core/theme/app_theme.dart';
import '../../models/professor_admin.dart';
import '../../models/system_models.dart';
import '../../services/app_controller.dart';
import '../../widgets/common_widgets.dart';
import 'professor_csv_dialog.dart';
import 'professor_detail_dialog.dart';
import 'professor_form_dialog.dart';

class TeachersPage extends StatefulWidget {
  const TeachersPage({required this.controller, super.key});
  final AppController controller;

  @override
  State<TeachersPage> createState() => _TeachersPageState();
}

class _TeachersPageState extends State<TeachersPage> {
  final _searchField = TextEditingController();
  List<AdminProfessor> _results = [];
  String _query = '';
  bool? _active;
  bool _hasMore = false;
  bool _loading = true;
  String? _error;
  int _request = 0;

  @override
  void initState() {
    super.initState();
    _load();
  }

  @override
  void dispose() {
    _searchField.dispose();
    super.dispose();
  }

  Future<void> _load({bool append = false, bool openBadge = false}) async {
    final request = ++_request;
    final offset = append ? _results.length : 0;
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final page = await widget.controller.api.searchProfessors(
        query: _query,
        active: _active,
        offset: offset,
      );
      if (!mounted || request != _request) return;
      setState(() {
        _results = append ? [..._results, ...page.items] : page.items;
        _hasMore = page.hasMore;
        _loading = false;
      });
      if (page.matchedBadgeId case final int id when openBadge) {
        await _openDetail(id);
      }
    } on ApiException catch (error) {
      if (!mounted || request != _request) return;
      setState(() {
        _error = error.message;
        _loading = false;
        if (!append) {
          _results = [];
          _hasMore = false;
        }
      });
    }
  }

  void _submitSearch() {
    _query = _searchField.text.trim();
    _load(openBadge: true);
  }

  Future<void> _create() async {
    final saved = await showDialog<Professor>(
      context: context,
      builder: (_) => ProfessorFormDialog(api: widget.controller.api),
    );
    if (!mounted || saved == null) return;
    ScaffoldMessenger.of(context)
        .showSnackBar(const SnackBar(content: Text('Professor cadastrado.')));
    await _openDetail(saved.id);
  }

  Future<void> _openDetail(int id) async {
    await showDialog<void>(
      context: context,
      builder: (_) => ProfessorDetailDialog(api: widget.controller.api, id: id),
    );
    if (mounted) await _load();
  }

  Future<void> _import() async {
    final result = await showDialog<ProfessorCsvCounts>(
      context: context,
      barrierDismissible: false,
      builder: (_) => ProfessorCsvDialog(api: widget.controller.api),
    );
    if (!mounted || result == null) return;
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: Text(
          'Importação concluída. ${result.created} inclusões, '
          '${result.updated} alterações e ${result.unchanged} sem mudança.',
        ),
      ),
    );
    await _load();
  }

  @override
  Widget build(BuildContext context) => Column(
    crossAxisAlignment: CrossAxisAlignment.stretch,
    children: [
      const PageHeading(
        'Professores',
        'Consulte os cadastros e gerencie o acesso ao armário.',
      ),
      SectionCard(
        padding: const EdgeInsets.all(AppSpacing.lg),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Wrap(
              spacing: AppSpacing.sm,
              runSpacing: AppSpacing.sm,
              children: [
                FilledButton.icon(
                  onPressed: _create,
                  icon: const Icon(Icons.person_add_alt_outlined),
                  label: const Text('Cadastrar professor'),
                ),
                OutlinedButton.icon(
                  onPressed: _import,
                  icon: const Icon(Icons.upload_file_outlined),
                  label: const Text('Importar CSV'),
                ),
              ],
            ),
            const SizedBox(height: AppSpacing.lg),
            LayoutBuilder(
              builder: (context, constraints) {
                final field = TextField(
                  key: const Key('professor-directory-search'),
                  controller: _searchField,
                  textInputAction: TextInputAction.search,
                  autocorrect: false,
                  enableSuggestions: false,
                  onSubmitted: (_) => _submitSearch(),
                  maxLength: 120,
                  decoration: InputDecoration(
                    labelText: 'Nome, matrícula ou crachá',
                    hintText: 'Digite ou leia o crachá',
                    prefixIcon: const Icon(Icons.search),
                    counterText: '',
                    suffixIcon: IconButton(
                      tooltip: 'Limpar busca',
                      icon: const Icon(Icons.close),
                      onPressed: () {
                        _searchField.clear();
                        _submitSearch();
                      },
                    ),
                  ),
                );
                final button = OutlinedButton(
                  onPressed: _submitSearch,
                  child: const Text('Buscar'),
                );
                if (constraints.maxWidth < 480) {
                  return Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      field,
                      const SizedBox(height: AppSpacing.sm),
                      button,
                    ],
                  );
                }
                return Row(
                  children: [
                    Expanded(child: field),
                    const SizedBox(width: AppSpacing.sm),
                    button,
                  ],
                );
              },
            ),
            const SizedBox(height: AppSpacing.sm),
            Wrap(
              spacing: AppSpacing.sm,
              children: [
                for (final filter in [
                  (null, 'Todos'),
                  (true, 'Ativos'),
                  (false, 'Inativos'),
                ])
                  ChoiceChip(
                    label: Text(filter.$2),
                    selected: _active == filter.$1,
                    onSelected: (selected) {
                      if (!selected) return;
                      _active = filter.$1;
                      _query = _searchField.text.trim();
                      _load();
                    },
                  ),
              ],
            ),
            const SizedBox(height: AppSpacing.md),
            if (_loading) const LinearProgressIndicator(),
            if (_error case final error?) ...[
              InlineNotice(message: error),
              TextButton(
                onPressed: _load,
                child: const Text('Tentar novamente'),
              ),
            ],
            if (!_loading && _error == null && _results.isEmpty)
              Padding(
                padding: const EdgeInsets.symmetric(vertical: AppSpacing.md),
                child: Text(
                  _query.isEmpty && _active == null
                      ? 'Nenhum professor cadastrado.'
                      : 'Nenhum professor encontrado com essa busca.',
                ),
              ),
            for (final result in _results) ...[
              const Divider(height: 1),
              ListTile(
                contentPadding: EdgeInsets.zero,
                leading: const Icon(Icons.person_outline),
                title: Text(result.professor.name),
                subtitle: Text(
                  '${result.professor.registration} · ${result.maskedBadge}'
                  ' · ${result.professor.active ? 'Ativo' : 'Inativo'}',
                ),
                trailing: const Icon(Icons.chevron_right),
                onTap: () => _openDetail(result.professor.id),
              ),
            ],
            if (_hasMore)
              Align(
                alignment: Alignment.centerLeft,
                child: TextButton(
                  onPressed: _loading ? null : () => _load(append: true),
                  child: const Text('Carregar mais'),
                ),
              ),
          ],
        ),
      ),
    ],
  );
}
