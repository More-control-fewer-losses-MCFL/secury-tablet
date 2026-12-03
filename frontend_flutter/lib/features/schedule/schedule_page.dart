import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../../core/network/api_exception.dart';
import '../../core/theme/app_theme.dart';
import '../../core/utils/display.dart';
import '../../models/schedule_models.dart';
import '../../services/app_controller.dart';
import '../../services/system_api.dart';
import '../../widgets/common_widgets.dart';
import '../notices/notices_card.dart';

const _monthNames = [
  'janeiro',
  'fevereiro',
  'março',
  'abril',
  'maio',
  'junho',
  'julho',
  'agosto',
  'setembro',
  'outubro',
  'novembro',
  'dezembro',
];
const _weekdayNames = [
  'segunda-feira',
  'terça-feira',
  'quarta-feira',
  'quinta-feira',
  'sexta-feira',
  'sábado',
  'domingo',
];
const _weekdayShort = ['Seg', 'Ter', 'Qua', 'Qui', 'Sex', 'Sáb', 'Dom'];

String _tablets(int count) => count == 1 ? '1 tablet' : '$count tablets';

String _monthLabel(DateTime month) =>
    '${_monthNames[month.month - 1]} de ${month.year}';

String _longDate(DateTime day) =>
    '${_weekdayNames[day.weekday - 1]}, ${formatDate(day)}';

Color _bookingColor(String status) => switch (status) {
  'FULFILLED' => AppTheme.success,
  'CANCELLED' => AppTheme.muted,
  _ => AppTheme.blue,
};

/// Reserva de tablets por dia e turno. O professor reserva e cancela as suas
/// reservas; o administrador acompanha e cancela as de qualquer professor.
class SchedulePage extends StatefulWidget {
  const SchedulePage({required this.controller, this.today, super.key});

  final AppController controller;

  /// Só para testes: fixa o "hoje" do calendário.
  final DateTime? today;

  @override
  State<SchedulePage> createState() => _SchedulePageState();
}

class _SchedulePageState extends State<SchedulePage> {
  late DateTime month;
  DateTime? selected;
  late Future<MonthCalendar> calendar;
  late Future<List<Booking>> bookings;
  Future<DayAvailability>? availability;
  String? slot;
  final quantityController = TextEditingController(text: '1');
  final purposeController = TextEditingController();
  final classController = TextEditingController();
  bool submitting = false;
  bool onlySelectedDay = true;
  String? formError;
  String? formSuccess;
  String? listError;
  String? listSuccess;

  SystemApi get api => widget.controller.api;
  bool get isAdmin => widget.controller.isAdmin;

  DateTime get today {
    final now = widget.today ?? DateTime.now();
    return DateTime(now.year, now.month, now.day);
  }

  @override
  void initState() {
    super.initState();
    month = DateTime(today.year, today.month);
    calendar = api.monthCalendar(month.year, month.month);
    bookings = _loadBookings();
  }

  @override
  void dispose() {
    quantityController.dispose();
    purposeController.dispose();
    classController.dispose();
    super.dispose();
  }

  Future<List<Booking>> _loadBookings() => api.bookings(
    start: month,
    end: DateTime(month.year, month.month + 1, 0),
    includeCancelled: true,
  );

  String _message(Object? error, String fallback) =>
      error is ApiException ? error.message : fallback;

  void _changeMonth(int delta) {
    final next = DateTime(month.year, month.month + delta);
    setState(() {
      month = next;
      final current = selected;
      if (current != null &&
          (current.year != next.year || current.month != next.month)) {
        selected = null;
        availability = null;
        slot = null;
      }
      calendar = api.monthCalendar(month.year, month.month);
      bookings = _loadBookings();
    });
  }

  void _selectDay(DateTime day) {
    setState(() {
      selected = day;
      slot = null;
      formError = null;
      formSuccess = null;
      availability = api.dayAvailability(day);
    });
  }

  void _refreshAll() {
    setState(() {
      calendar = api.monthCalendar(month.year, month.month);
      bookings = _loadBookings();
      final current = selected;
      if (current != null) availability = api.dayAvailability(current);
    });
  }

  ScheduleSlot? _slotOf(DayAvailability data, String? code) {
    for (final option in data.slots) {
      if (option.code == code) return option;
    }
    return null;
  }

  Future<void> _submit(DayAvailability data) async {
    if (submitting) return;
    final day = selected;
    final code = slot;
    final option = _slotOf(data, code);
    if (day == null || code == null || option == null) {
      setState(() => formError = 'Escolha o horário.');
      return;
    }
    final quantity = int.tryParse(quantityController.text.trim());
    if (quantity == null || quantity < 1) {
      setState(() => formError = 'Informe a quantidade de tablets.');
      return;
    }
    if (quantity > option.free) {
      setState(
        () => formError =
            'Só há ${option.free} tablet(s) livre(s) nesse horário.',
      );
      return;
    }
    final purpose = purposeController.text.trim();
    if (purpose.length < 3) {
      setState(() => formError = 'Informe a finalidade.');
      return;
    }
    final className = classController.text.trim();
    if (className.isEmpty) {
      setState(() => formError = 'Informe a turma.');
      return;
    }
    setState(() {
      submitting = true;
      formError = null;
      formSuccess = null;
    });
    try {
      final booking = await api.createBooking(
        day: day,
        slot: code,
        quantity: quantity,
        purpose: purpose,
        className: className,
      );
      if (!mounted) return;
      quantityController.text = '1';
      purposeController.clear();
      setState(() {
        slot = null;
        formSuccess =
            'Reserva feita: ${_tablets(booking.quantity)} em '
            '${formatDate(booking.date)}, ${booking.slotLabel}.';
      });
      _refreshAll();
    } on ApiException catch (exception) {
      if (mounted) setState(() => formError = exception.message);
    } on FormatException catch (exception) {
      if (mounted) setState(() => formError = exception.message);
    } finally {
      if (mounted) setState(() => submitting = false);
    }
  }

  Future<void> _cancel(Booking booking) async {
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: const Text('Cancelar reserva?'),
        content: Text(
          '${_tablets(booking.quantity)} em ${formatDate(booking.date)}, '
          '${booking.slotLabel}. Os tablets voltam a ficar livres para os '
          'outros professores.',
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(dialogContext, false),
            child: const Text('Manter reserva'),
          ),
          FilledButton(
            key: const Key('confirm-cancel-booking'),
            onPressed: () => Navigator.pop(dialogContext, true),
            child: const Text('Cancelar reserva'),
          ),
        ],
      ),
    );
    if (confirmed != true || !mounted) return;
    try {
      await api.cancelBooking(booking.id);
      if (!mounted) return;
      setState(() {
        listError = null;
        listSuccess = 'Reserva cancelada.';
      });
      _refreshAll();
    } on ApiException catch (exception) {
      if (mounted) {
        setState(() {
          listSuccess = null;
          listError = exception.message;
        });
      }
    } on FormatException catch (exception) {
      if (mounted) {
        setState(() {
          listSuccess = null;
          listError = exception.message;
        });
      }
    }
  }

  @override
  Widget build(BuildContext context) => Column(
    crossAxisAlignment: CrossAxisAlignment.start,
    children: [
      PageHeading(
        isAdmin ? 'Agendamentos' : 'Agendar tablets',
        isAdmin
            ? 'Reservas por dia e turno. O administrador pode cancelar qualquer reserva.'
            : 'Reserve tablets por dia e turno. O que sobrar depois das reservas continua disponível para retirada na hora.',
      ),
      if (!isAdmin) NoticesCard(api: api),
      LayoutBuilder(
        builder: (context, constraints) {
          final calendarCard = _calendarCard();
          final panel = _dayPanel();
          if (constraints.maxWidth >= 960) {
            return Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Expanded(flex: 5, child: calendarCard),
                const SizedBox(width: AppSpacing.lg),
                Expanded(flex: 4, child: panel),
              ],
            );
          }
          return Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              calendarCard,
              const SizedBox(height: AppSpacing.lg),
              panel,
            ],
          );
        },
      ),
      const SizedBox(height: AppSpacing.lg),
      _bookingsCard(),
    ],
  );

  Widget _calendarCard() {
    final textTheme = Theme.of(context).textTheme;
    return SectionCard(
      padding: const EdgeInsets.all(AppSpacing.md),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Row(
            children: [
              IconButton(
                key: const Key('month-previous'),
                onPressed: () => _changeMonth(-1),
                tooltip: 'Mês anterior',
                icon: const Icon(Icons.chevron_left_outlined),
              ),
              Expanded(
                child: Semantics(
                  header: true,
                  child: Text(
                    _monthLabel(month),
                    key: const Key('month-label'),
                    textAlign: TextAlign.center,
                    style: textTheme.titleMedium,
                  ),
                ),
              ),
              IconButton(
                key: const Key('month-next'),
                onPressed: () => _changeMonth(1),
                tooltip: 'Próximo mês',
                icon: const Icon(Icons.chevron_right_outlined),
              ),
            ],
          ),
          const SizedBox(height: AppSpacing.xs),
          Row(
            children: [
              for (final name in _weekdayShort)
                Expanded(
                  child: Text(
                    name,
                    textAlign: TextAlign.center,
                    style: textTheme.labelSmall?.copyWith(
                      color: AppTheme.muted,
                    ),
                  ),
                ),
            ],
          ),
          const SizedBox(height: AppSpacing.xxs),
          FutureBuilder<MonthCalendar>(
            future: calendar,
            builder: (context, snapshot) {
              if (snapshot.hasError) {
                return ErrorPanel(
                  message: _message(
                    snapshot.error,
                    'Não foi possível carregar o calendário.',
                  ),
                  onRetry: _refreshAll,
                );
              }
              return _grid(snapshot.data);
            },
          ),
        ],
      ),
    );
  }

  Widget _grid(MonthCalendar? data) {
    final days = DateTime(month.year, month.month + 1, 0).day;
    final offset = month.weekday - 1;
    final rows = <Widget>[];
    var first = 1 - offset;
    while (first <= days) {
      rows.add(
        Row(
          children: [
            for (var column = 0; column < 7; column++)
              Expanded(child: _cell(first + column, days, data)),
          ],
        ),
      );
      first += 7;
    }
    return Column(children: rows);
  }

  Widget _cell(int dayNumber, int days, MonthCalendar? data) {
    if (dayNumber < 1 || dayNumber > days) return const SizedBox(height: 56);
    final textTheme = Theme.of(context).textTheme;
    final scheme = Theme.of(context).colorScheme;
    final date = DateTime(month.year, month.month, dayNumber);
    final past = date.isBefore(today);
    final isToday = date == today;
    final isSelected = selected == date;
    final free = past ? null : data?.dayOf(date)?.free;
    return Padding(
      padding: const EdgeInsets.all(2),
      child: Material(
        color: isSelected ? scheme.primaryContainer : Colors.transparent,
        shape: RoundedRectangleBorder(
          borderRadius: AppRadius.control,
          side: BorderSide(
            color: isToday ? scheme.primary : AppTheme.border,
            width: isToday ? 2 : 1,
          ),
        ),
        child: InkWell(
          key: Key('day-$dayNumber'),
          customBorder: const RoundedRectangleBorder(
            borderRadius: AppRadius.control,
          ),
          onTap: past ? null : () => _selectDay(date),
          child: SizedBox(
            height: 52,
            child: Column(
              mainAxisAlignment: MainAxisAlignment.center,
              children: [
                Text(
                  '$dayNumber',
                  style: textTheme.titleSmall?.copyWith(
                    color: past ? AppTheme.muted : AppTheme.text,
                    fontWeight: isSelected ? FontWeight.w700 : null,
                  ),
                ),
                if (free != null)
                  FittedBox(
                    fit: BoxFit.scaleDown,
                    child: Text(
                      '$free livres',
                      style: textTheme.labelSmall?.copyWith(
                        color: AppTheme.muted,
                      ),
                    ),
                  ),
              ],
            ),
          ),
        ),
      ),
    );
  }

  Widget _dayPanel() {
    final day = selected;
    if (day == null) {
      return const SectionCard(
        padding: EdgeInsets.all(AppSpacing.lg),
        child: StateMessage(
          message: 'Toque em um dia do calendário para ver os horários.',
          icon: Icons.touch_app_outlined,
        ),
      );
    }
    return FutureBuilder<DayAvailability>(
      future: availability,
      builder: (context, snapshot) {
        if (snapshot.hasError) {
          return ErrorPanel(
            message: _message(
              snapshot.error,
              'Não foi possível carregar os horários.',
            ),
            onRetry: () => _selectDay(day),
          );
        }
        if (!snapshot.hasData) {
          return const SectionCard(
            child: Padding(
              padding: EdgeInsets.all(AppSpacing.lg),
              child: Center(child: CircularProgressIndicator()),
            ),
          );
        }
        return _slotsCard(day, snapshot.requireData);
      },
    );
  }

  Widget _slotsCard(DateTime day, DayAvailability data) {
    final textTheme = Theme.of(context).textTheme;
    final option = _slotOf(data, slot);
    return SectionCard(
      padding: const EdgeInsets.all(AppSpacing.lg),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          SectionTitle(_longDate(day)),
          const SizedBox(height: AppSpacing.xxs),
          Text(
            'Capacidade do dia: ${_tablets(data.capacity)}.',
            style: textTheme.bodySmall?.copyWith(color: AppTheme.muted),
          ),
          const SizedBox(height: AppSpacing.sm),
          for (final item in data.slots)
            ListTile(
              key: Key('slot-${item.code}'),
              enabled: item.free > 0,
              selected: slot == item.code,
              contentPadding: EdgeInsets.zero,
              leading: Icon(
                isAdmin
                    ? Icons.schedule_outlined
                    : slot == item.code
                    ? Icons.radio_button_checked
                    : Icons.radio_button_unchecked,
              ),
              title: Text(item.label),
              subtitle: Text(
                '${item.times} · ${item.free} '
                '${item.free == 1 ? 'livre' : 'livres'}',
              ),
              onTap: isAdmin || item.free == 0
                  ? null
                  : () => setState(() {
                      slot = item.code;
                      formError = null;
                      formSuccess = null;
                    }),
            ),
          if (!isAdmin && option != null) ...[
            const Divider(height: AppSpacing.xl),
            TextField(
              key: const Key('booking-quantity'),
              controller: quantityController,
              enabled: !submitting,
              keyboardType: TextInputType.number,
              inputFormatters: [FilteringTextInputFormatter.digitsOnly],
              decoration: InputDecoration(
                labelText: 'Quantidade de tablets',
                helperText: 'Até ${_tablets(option.free)} neste horário.',
              ),
            ),
            const SizedBox(height: AppSpacing.sm),
            TextField(
              key: const Key('booking-purpose'),
              controller: purposeController,
              enabled: !submitting,
              maxLength: 200,
              decoration: const InputDecoration(labelText: 'Finalidade'),
            ),
            TextField(
              key: const Key('booking-class'),
              controller: classController,
              enabled: !submitting,
              maxLength: 100,
              decoration: const InputDecoration(labelText: 'Turma'),
            ),
            if (formError != null) ...[
              const SizedBox(height: AppSpacing.xs),
              InlineNotice(message: formError!),
            ],
            const SizedBox(height: AppSpacing.sm),
            FilledButton.icon(
              key: const Key('booking-submit'),
              onPressed: submitting ? null : () => _submit(data),
              icon: const Icon(Icons.event_available_outlined),
              label: Text(submitting ? 'Reservando...' : 'Reservar'),
            ),
          ],
          if (isAdmin)
            const Padding(
              padding: EdgeInsets.only(top: AppSpacing.sm),
              child: HintNote(
                'A reserva é feita pelo próprio professor, na área dele.',
              ),
            ),
          if (formError != null && (isAdmin || option == null)) ...[
            const SizedBox(height: AppSpacing.xs),
            InlineNotice(message: formError!),
          ],
          if (formSuccess != null) ...[
            const SizedBox(height: AppSpacing.sm),
            InlineNotice(
              key: const Key('booking-success'),
              message: formSuccess!,
              color: AppTheme.success,
              icon: Icons.check_circle_outline,
            ),
          ],
        ],
      ),
    );
  }

  Widget _bookingsCard() => FutureBuilder<List<Booking>>(
    future: bookings,
    builder: (context, snapshot) {
      if (snapshot.hasError) {
        return ErrorPanel(
          message: _message(
            snapshot.error,
            'Não foi possível carregar as reservas.',
          ),
          onRetry: _refreshAll,
        );
      }
      if (!snapshot.hasData) {
        return const SectionCard(
          child: Padding(
            padding: EdgeInsets.all(AppSpacing.lg),
            child: Center(child: CircularProgressIndicator()),
          ),
        );
      }
      final day = selected;
      final scopeDay = onlySelectedDay ? day : null;
      final items = scopeDay != null
          ? snapshot.requireData.where((item) => item.date == scopeDay).toList()
          : snapshot.requireData;
      final title = isAdmin ? 'Reservas' : 'Minhas reservas';
      return SectionCard(
        padding: const EdgeInsets.all(AppSpacing.lg),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            SectionTitle(
              scopeDay != null
                  ? '$title de ${formatDate(scopeDay)}'
                  : '$title de ${_monthLabel(month)}',
              action: day == null
                  ? null
                  : TextButton(
                      key: const Key('bookings-scope'),
                      onPressed: () =>
                          setState(() => onlySelectedDay = !onlySelectedDay),
                      child: Text(
                        scopeDay != null
                            ? 'Ver o mês inteiro'
                            : 'Ver só o dia escolhido',
                      ),
                    ),
            ),
            const SizedBox(height: AppSpacing.sm),
            if (listError != null) ...[
              InlineNotice(message: listError!),
              const SizedBox(height: AppSpacing.sm),
            ],
            if (listSuccess != null) ...[
              InlineNotice(
                key: const Key('cancel-success'),
                message: listSuccess!,
                color: AppTheme.success,
                icon: Icons.check_circle_outline,
              ),
              const SizedBox(height: AppSpacing.sm),
            ],
            if (items.isEmpty)
              const StateMessage(
                message: 'Nenhuma reserva neste período.',
                icon: Icons.event_busy_outlined,
              )
            else
              for (var index = 0; index < items.length; index++) ...[
                if (index > 0) const Divider(height: AppSpacing.lg),
                _bookingTile(items[index]),
              ],
          ],
        ),
      );
    },
  );

  Widget _bookingTile(Booking booking) {
    final textTheme = Theme.of(context).textTheme;
    return Column(
      key: Key('booking-${booking.id}'),
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    '${formatDate(booking.date)} · ${booking.slotLabel}',
                    style: textTheme.titleSmall,
                  ),
                  Text(booking.times, style: textTheme.bodySmall),
                ],
              ),
            ),
            const SizedBox(width: AppSpacing.sm),
            StatusPill(
              bookingStatusLabel(booking.status),
              color: _bookingColor(booking.status),
            ),
          ],
        ),
        const SizedBox(height: AppSpacing.xxs),
        Text(
          '${_tablets(booking.quantity)} · Turma ${booking.className}',
          style: textTheme.bodyMedium,
        ),
        if (isAdmin)
          Text(
            '${booking.professorName} (${booking.registration})',
            style: textTheme.bodyMedium,
          ),
        Text(
          booking.purpose,
          style: textTheme.bodySmall?.copyWith(color: AppTheme.muted),
        ),
        if (booking.wasAdjusted) ...[
          const SizedBox(height: AppSpacing.xs),
          InlineNotice(
            live: false,
            color: AppTheme.warning,
            icon: Icons.build_circle_outlined,
            title: 'Reserva ajustada',
            message: (booking.adjustmentNote ?? '').isNotEmpty
                ? booking.adjustmentNote!
                : 'Pedido original: ${_tablets(booking.originalQuantity)}.',
            hint: 'Pedido original: ${_tablets(booking.originalQuantity)}.',
          ),
        ],
        if (booking.scheduled) ...[
          const SizedBox(height: AppSpacing.xs),
          Align(
            alignment: Alignment.centerRight,
            child: OutlinedButton(
              key: Key('cancel-booking-${booking.id}'),
              onPressed: () => _cancel(booking),
              child: const Text('Cancelar reserva'),
            ),
          ),
        ],
      ],
    );
  }
}
