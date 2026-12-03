/// Modelos do agendamento de tablets e dos avisos ao professor.

class SchedulePart {
  const SchedulePart({
    required this.code,
    required this.label,
    required this.reserved,
    required this.free,
  });

  final String code;
  final String label;
  final int reserved;
  final int free;

  factory SchedulePart.fromJson(Map<String, dynamic> json) => SchedulePart(
    code: _string(json['code']),
    label: _string(json['label']),
    reserved: _int(json['reserved']),
    free: _int(json['free']),
  );
}

/// Uma opção que o professor pode escolher (turno inteiro ou só uma parte).
class ScheduleSlot {
  const ScheduleSlot({
    required this.code,
    required this.label,
    required this.times,
    required this.free,
  });

  final String code;
  final String label;
  final String times;

  /// Quantos tablets ainda podem ser pedidos nessa opção (o menor entre as partes).
  final int free;

  factory ScheduleSlot.fromJson(Map<String, dynamic> json) => ScheduleSlot(
    code: _string(json['code']),
    label: _string(json['label']),
    times: _string(json['times']),
    free: _int(json['free']),
  );
}

class DayAvailability {
  const DayAvailability({
    required this.date,
    required this.capacity,
    required this.parts,
    required this.slots,
  });

  final DateTime date;
  final int capacity;
  final List<SchedulePart> parts;
  final List<ScheduleSlot> slots;

  factory DayAvailability.fromJson(Map<String, dynamic> json) =>
      DayAvailability(
        date: _day(json['date']),
        capacity: _int(json['capacity']),
        parts: _list(json['parts']).map(SchedulePart.fromJson).toList(),
        slots: _list(json['slots']).map(ScheduleSlot.fromJson).toList(),
      );
}

class CalendarDay {
  const CalendarDay({
    required this.date,
    required this.capacity,
    required this.bookings,
    required this.reserved,
  });

  final DateTime date;
  final int capacity;
  final int bookings;
  final Map<String, int> reserved;

  /// Maior número de tablets reservados em uma parte do dia.
  int get peakReserved =>
      reserved.values.fold(0, (peak, value) => value > peak ? value : peak);

  /// Tablets que ainda dá para reservar em todas as partes do dia.
  int get free => capacity - peakReserved < 0 ? 0 : capacity - peakReserved;

  factory CalendarDay.fromJson(Map<String, dynamic> json) {
    final reserved = json['reserved'];
    return CalendarDay(
      date: _day(json['date']),
      capacity: _int(json['capacity']),
      bookings: _int(json['bookings']),
      reserved: reserved is Map
          ? {for (final e in reserved.entries) e.key.toString(): _int(e.value)}
          : const {},
    );
  }
}

class MonthCalendar {
  const MonthCalendar({required this.month, required this.days});

  final String month;
  final List<CalendarDay> days;

  CalendarDay? dayOf(DateTime date) {
    for (final day in days) {
      if (day.date.year == date.year &&
          day.date.month == date.month &&
          day.date.day == date.day) {
        return day;
      }
    }
    return null;
  }

  factory MonthCalendar.fromJson(Map<String, dynamic> json) => MonthCalendar(
    month: _string(json['month']),
    days: _list(json['days']).map(CalendarDay.fromJson).toList(),
  );
}

class Booking {
  const Booking({
    required this.id,
    required this.date,
    required this.slot,
    required this.slotLabel,
    required this.times,
    required this.quantity,
    required this.originalQuantity,
    required this.purpose,
    required this.className,
    required this.status,
    required this.professorId,
    required this.professorName,
    required this.registration,
    this.adjustmentNote,
  });

  final int id;
  final DateTime date;
  final String slot;
  final String slotLabel;
  final String times;
  final int quantity;
  final int originalQuantity;
  final String? adjustmentNote;
  final String purpose;
  final String className;
  final String status;
  final int professorId;
  final String professorName;
  final String registration;

  bool get scheduled => status == 'SCHEDULED';
  bool get wasAdjusted =>
      originalQuantity != quantity || (adjustmentNote ?? '').isNotEmpty;

  factory Booking.fromJson(Map<String, dynamic> json) => Booking(
    id: _int(json['id']),
    date: _day(json['date']),
    slot: _string(json['slot']),
    slotLabel: _string(json['slot_label']),
    times: _string(json['times']),
    quantity: _int(json['quantity']),
    originalQuantity: _int(json['original_quantity']),
    adjustmentNote: json['adjustment_note']?.toString(),
    purpose: _string(json['purpose']),
    className: _string(json['class_name']),
    status: _string(json['status']),
    professorId: _int(json['professor_id']),
    professorName: _string(json['professor_name']),
    registration: _string(json['registration']),
  );
}

class AppNotice {
  const AppNotice({
    required this.id,
    required this.kind,
    required this.title,
    required this.message,
    required this.createdAt,
    required this.read,
  });

  final int id;
  final String kind;
  final String title;
  final String message;
  final DateTime createdAt;
  final bool read;

  factory AppNotice.fromJson(Map<String, dynamic> json) => AppNotice(
    id: _int(json['id']),
    kind: _string(json['kind']),
    title: _string(json['title']),
    message: _string(json['message']),
    createdAt: DateTime.tryParse(_string(json['created_at']))?.toLocal() ??
        DateTime.now(),
    read: json['read'] == true,
  );
}

class NoticeList {
  const NoticeList({required this.unread, required this.items});

  final int unread;
  final List<AppNotice> items;

  factory NoticeList.fromJson(Map<String, dynamic> json) => NoticeList(
    unread: _int(json['unread']),
    items: _list(json['items']).map(AppNotice.fromJson).toList(),
  );
}

String bookingStatusLabel(String status) => switch (status) {
  'SCHEDULED' => 'Agendado',
  'FULFILLED' => 'Retirado',
  'CANCELLED' => 'Cancelado',
  _ => status,
};

List<Map<String, dynamic>> _list(Object? value) {
  if (value is! List) {
    throw const FormatException('Formato inesperado recebido da API.');
  }
  return value.map((item) {
    if (item is Map<String, dynamic>) return item;
    throw const FormatException('Formato inesperado recebido da API.');
  }).toList(growable: false);
}

int _int(Object? value) {
  if (value is num) return value.toInt();
  throw const FormatException('Número inválido recebido da API.');
}

String _string(Object? value) {
  if (value is String) return value;
  throw const FormatException('Texto inválido recebido da API.');
}

/// Data sem horário ("aaaa-mm-dd"), sempre à meia-noite local.
DateTime _day(Object? value) {
  final text = _string(value);
  final parsed = DateTime.tryParse(text.length >= 10 ? text.substring(0, 10) : text);
  if (parsed == null) {
    throw const FormatException('Data inválida recebida da API.');
  }
  return DateTime(parsed.year, parsed.month, parsed.day);
}
