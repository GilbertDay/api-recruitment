import re
import pdfplumber


class CVParserService:
    """
    Service untuk mengekstrak data CV dari file PDF menggunakan pdfplumber.
    
    Pendekatan dinamis: section header dideteksi secara heuristik,
    dan key JSON menggunakan teks asli dari PDF (di-normalize jadi snake_case).
    Tidak perlu maintain daftar keyword — parser adaptif terhadap format apapun.
    """

    # Regex patterns
    EMAIL_PATTERN = re.compile(r'[\w.+-]+@[\w-]+\.[\w.-]+')
    PHONE_PATTERN = re.compile(
        r'(?:\+?\d{1,4}[\s.-]?)?(?:\(?\d{2,4}\)?[\s.-]?)?\d{3,4}[\s.-]?\d{3,5}'
    )
    LINKEDIN_PATTERN = re.compile(
        r'(?:linkedin\.com/in/|linkedin:\s*)([\w-]+)', re.IGNORECASE
    )
    GITHUB_PATTERN = re.compile(
        r'(?:github\.com/|github:\s*)([\w-]+)', re.IGNORECASE
    )

    DATE_RANGE_PATTERN = re.compile(
        r'(\b(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|'
        r'Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)'
        r'\s*\d{0,4}\s*[-–—]\s*'
        r'(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|'
        r'Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?'
        r'|Present|Current|Sekarang|Now)\s*\d{0,4}\b)',
        re.IGNORECASE
    )

    YEAR_RANGE_PATTERN = re.compile(
        r'\b(\d{4})\s*[-–—]\s*((?:\d{4})|Present|Current|Sekarang|Now)\b',
        re.IGNORECASE
    )

    ID_DATE_RANGE_PATTERN = re.compile(
        r'(\b(?:Januari|Februari|Maret|April|Mei|Juni|Juli|Agustus|'
        r'September|Oktober|November|Desember)'
        r'[\s]*[-–—][\s]*'
        r'(?:Januari|Februari|Maret|April|Mei|Juni|Juli|Agustus|'
        r'September|Oktober|November|Desember|Sekarang)'
        r'\s*\d{4}\b)',
        re.IGNORECASE
    )

    DEGREE_PATTERN = re.compile(
        r'\b(S\.?1|S\.?2|S\.?3|S\.?Kom|S\.?T|S\.?E|S\.?H|S\.?Pd|S\.?Si|S\.?Ked|'
        r'Bachelor|Master|PhD|Doctorate|Diploma|D\.?3|D\.?4|'
        r'B\.?Sc?|B\.?A|B\.?Eng|M\.?Sc?|M\.?A|M\.?Eng|MBA|'
        r'Sarjana|Magister|Doktor)\b',
        re.IGNORECASE
    )

    BULLET_PATTERN = re.compile(r'^[\s]*[•●○▪▸►◆\-\*\>]\s*')

    # Panjang maksimal baris agar dianggap section header
    MAX_HEADER_LENGTH = 55

    def __init__(self):
        self.raw_text = ""
        self.lines = []
        self.tables = []

    # ══════════════════════════════════════════════
    # Public API
    # ══════════════════════════════════════════════

    def parse(self, file_path_or_file) -> dict:
        """Entry point utama untuk parsing PDF CV."""
        self._extract_content(file_path_or_file)
        sections = self._identify_sections()
        return self._build_structured_data(sections)

    # ══════════════════════════════════════════════
    # Extraction
    # ══════════════════════════════════════════════

    def _extract_content(self, file_path_or_file):
        """Ekstrak teks dan tabel dari PDF menggunakan pdfplumber."""
        all_text = []
        all_tables = []

        with pdfplumber.open(file_path_or_file) as pdf:
            for page in pdf.pages:
                text = page.extract_text()
                if text:
                    all_text.append(text)
                tables = page.extract_tables()
                if tables:
                    all_tables.extend(tables)

        self.raw_text = "\n".join(all_text)
        raw_lines = [
            line.strip()
            for line in self.raw_text.split('\n')
            if line.strip()
        ]
        self.lines = self._merge_continuation_lines(raw_lines)
        self.tables = all_tables

    # ══════════════════════════════════════════════
    # Line Continuation (PDF wrapping fix)
    # ══════════════════════════════════════════════

    def _merge_continuation_lines(self, lines: list) -> list:
        """
        Gabungkan baris lanjutan yang terpotong oleh PDF.
        - Baris dimulai huruf kecil = pasti lanjutan
        - Baris pendek setelah bullet yang belum selesai = lanjutan
        """
        if not lines:
            return []

        merged = [lines[0]]

        for i in range(1, len(lines)):
            current = lines[i]
            prev = merged[-1]

            # Jangan merge jika current adalah section header
            if self._is_section_header(current):
                merged.append(current)
                continue

            is_bullet = bool(self.BULLET_PATTERN.match(current))
            has_date = bool(self._find_date(current))
            prev_unfinished = not prev.rstrip().endswith(('.', '!', '?', ':', ')'))
            prev_is_header = self._is_section_header(prev)

            # Skenario 1: huruf kecil di awal = pasti lanjutan
            if (current[0].islower() and not is_bullet and
                    prev_unfinished and not prev_is_header):
                merged[-1] = prev + ' ' + current
                continue

            # Skenario 2: prev adalah bullet yang belum selesai,
            # current bukan bullet/date/header, dan total < 200 char
            combined_len = len(prev) + len(current) + 1
            if (not is_bullet and not has_date and prev_unfinished and
                    not prev_is_header and bool(self.BULLET_PATTERN.match(prev))
                    and combined_len < 200):
                merged[-1] = prev + ' ' + current
                continue

            merged.append(current)

        return merged

    # ══════════════════════════════════════════════
    # Section Header Detection (Heuristik)
    # ══════════════════════════════════════════════

    def _is_section_header(self, line: str) -> bool:
        """
        Deteksi apakah sebuah baris adalah section header berdasarkan heuristik:
        1. Baris pendek (< MAX_HEADER_LENGTH karakter)
        2. Bukan bullet point
        3. Tidak mengandung date range
        4. Tidak mengandung tanda kutip (bagian dari kalimat)
        5. Tidak mengandung colon diikuti value (baris data, bukan header)
        6. Mayoritas huruf besar (UPPERCASE HEADER) dengan min 5 huruf ATAU
           title case sangat pendek (max 2 kata, semua kapital awal)
        """
        cleaned = self._clean_header(line)
        if not cleaned:
            return False
        if len(cleaned) > self.MAX_HEADER_LENGTH:
            return False
        if self.BULLET_PATTERN.match(line):
            return False
        if self._find_date(line):
            return False

        # Baris dengan tanda kutip = bagian dari konten, bukan header
        if any(q in line for q in ['"', '\u201c', '\u201d', '\u2018', '\u2019']):
            return False

        # Baris dengan colon diikuti value = data line (misal "IPK : 3.76")
        if re.search(r':\s*\S', cleaned):
            return False

        # Cek apakah mayoritas huruf besar (UPPERCASE HEADER)
        alpha_chars = [c for c in cleaned if c.isalpha()]
        if not alpha_chars:
            return False

        upper_ratio = sum(1 for c in alpha_chars if c.isupper()) / len(alpha_chars)

        # Fully uppercase (misal: "PENDIDIKAN", "WORK EXPERIENCE")
        # Minimal 5 huruf agar fragmen pendek seperti "IPK" tidak lolos
        if upper_ratio >= 0.7 and len(alpha_chars) >= 5:
            return True

        # Title case pendek: max 2 kata, semua kata harus dimulai huruf besar
        # (misal: "Education", "Skills")
        # Dibatasi max 2 kata agar "Sistem Informasi" dll tidak lolos
        if (len(cleaned) < 30 and
                not any(c in cleaned for c in '.,;!?()') and
                not self.EMAIL_PATTERN.search(cleaned) and
                not re.search(r'\w-\w', cleaned)):
            words = cleaned.split()
            if len(words) <= 2 and all(w[0].isupper() for w in words):
                # Tambahan: minimal ada 1 kata >= 4 huruf
                if any(len(w) >= 4 for w in words):
                    return True

        return False

    def _clean_header(self, line: str) -> str:
        """Bersihkan line dari karakter dekoratif."""
        cleaned = re.sub(r'^[\s\-=_*#|:▪►●]+', '', line)
        cleaned = re.sub(r'[\s\-=_*#|:▪►●]+$', '', cleaned)
        return cleaned.strip()

    # ══════════════════════════════════════════════
    # Section Identification
    # ══════════════════════════════════════════════

    def _identify_sections(self) -> dict:
        """
        Identifikasi sections. Return dict { original_header: [lines] }.
        Section pertama (sebelum header apapun) disimpan dengan key '__header__'.
        Baris pertama yang berisi nama/kontak tetap masuk __header__ meskipun uppercase.
        """
        sections = {}
        section_order = []
        current_section = '__header__'
        sections[current_section] = []
        section_order.append(current_section)

        # Fase 1: kumpulkan header awal (nama, kontak) sebelum section pertama
        # Header awal = baris-baris sebelum section pertama yang punya konten di bawahnya
        header_ended = False

        for line in self.lines:
            if not header_ended:
                # Cek apakah baris ini berisi info kontak (email, phone, linkedin)
                has_contact = bool(
                    self.EMAIL_PATTERN.search(line) or
                    self.LINKEDIN_PATTERN.search(line) or
                    self.GITHUB_PATTERN.search(line) or
                    (self.PHONE_PATTERN.search(line) and
                     sum(c.isdigit() for c in line) > len(line) * 0.3)
                )

                if has_contact:
                    sections[current_section].append(line)
                    continue

                # Jika uppercase tapi belum ada section lain & header masih pendek,
                # anggap sebagai nama (bagian dari header)
                if (self._is_section_header(line) and
                        len(sections['__header__']) < 5):
                    # Cek apakah ini kemungkinan nama (baris pertama/kedua)
                    if len(sections['__header__']) <= 1:
                        sections[current_section].append(line)
                        continue
                    else:
                        # Ini section header sungguhan
                        header_ended = True
                        header_text = self._clean_header(line)
                        current_section = header_text
                        if current_section not in sections:
                            sections[current_section] = []
                            section_order.append(current_section)
                        continue
                else:
                    if self._is_section_header(line):
                        header_ended = True
                        header_text = self._clean_header(line)
                        current_section = header_text
                        if current_section not in sections:
                            sections[current_section] = []
                            section_order.append(current_section)
                        continue
                    sections[current_section].append(line)
                    continue

            # Fase 2: normal section detection
            if self._is_section_header(line):
                header_text = self._clean_header(line)
                current_section = header_text
                if current_section not in sections:
                    sections[current_section] = []
                    section_order.append(current_section)
            else:
                sections.setdefault(current_section, []).append(line)

        # Post-processing: merge orphan sections (0 content) kembali ke section sebelumnya
        sections, section_order = self._merge_orphan_sections(sections, section_order)

        return {'sections': sections, 'order': section_order}

    def _merge_orphan_sections(self, sections: dict, order: list):
        """
        Merge section yang memiliki 0 konten kembali ke section sebelumnya.
        Header text dari orphan section ditambahkan sebagai baris konten.
        """
        if len(order) <= 2:
            return sections, order

        merged_sections = {}
        merged_order = []

        for key in order:
            content = sections.get(key, [])

            if key == '__header__':
                merged_sections[key] = list(content)
                merged_order.append(key)
                continue

            # Jika section kosong (0 konten), merge ke section sebelumnya
            if len(content) == 0 and merged_order:
                prev_key = merged_order[-1]
                header_text = self._clean_header(key) if key != '__header__' else key
                merged_sections[prev_key].append(header_text)
            else:
                merged_sections[key] = list(content)
                merged_order.append(key)

        return merged_sections, merged_order

    # ══════════════════════════════════════════════
    # Structured Data Building
    # ══════════════════════════════════════════════

    def _build_structured_data(self, data: dict) -> dict:
        """
        Bangun output JSON. Key = header asli dari PDF (snake_case).
        Sesuai request: Tidak melakukan ekstraksi struktur kompleks (experience/education).
        Hanya me-return array baris teks per section agar LLM yang mengekstrak nilai-nilainya.
        """
        sections = data['sections']
        order = data['order']

        result = {}

        # Personal info dari header section
        header_lines = sections.get('__header__', [])
        result['personal_info'] = self._parse_personal_info(header_lines)

        for section_key in order:
            if section_key == '__header__':
                continue

            lines = sections[section_key]
            snake_key = self._to_snake_case(section_key)

            # Langsung gabungkan baris menjadi satu array
            result[snake_key] = [self._strip_bullet(l) for l in lines if l.strip()]

        result['raw_text'] = self.raw_text
        return result

    # ══════════════════════════════════════════════
    # Auto Parser — pilih format berdasarkan konten
    # ══════════════════════════════════════════════

    def _auto_parse(self, lines: list):
        """
        Otomatis pilih parser berdasarkan isi konten section.
        """
        if not lines:
            return []

        # Hitung karakteristik section
        has_dates = sum(1 for l in lines if self._find_date(l))
        has_bullets = sum(1 for l in lines if self.BULLET_PATTERN.match(l))
        has_colons = sum(1 for l in lines if ':' in self._strip_bullet(l))
        has_degree = any(self.DEGREE_PATTERN.search(l) for l in lines)
        total = len(lines)

        # Jika banyak date → experience-style (title/company/period/details)
        if has_dates >= 2 or (has_dates >= 1 and has_bullets >= 2):
            return self._parse_experience(lines)

        # Jika ada degree → education-style
        if has_degree and has_dates >= 1:
            return self._parse_education(lines)

        # Jika banyak colon → skills-style (category: items)
        if has_colons >= 2 and has_colons / total > 0.3:
            return self._parse_skills(lines)

        # Jika hanya 1-2 baris tanpa bullet → paragraph (summary)
        if total <= 3 and has_bullets == 0:
            text = ' '.join(l.strip() for l in lines)
            return text

        # Default → list
        return self._parse_list(lines)

    # ──────────────────────────────────────────────
    # Personal Info
    # ──────────────────────────────────────────────

    def _parse_personal_info(self, header_lines: list) -> dict:
        """Parse informasi personal dari header section."""
        combined = ' '.join(header_lines)

        info = {
            'name': self._extract_name(header_lines),
            'email': None,
            'phone': None,
            'linkedin': None,
            'github': None,
            'address': None,
        }

        m = self.EMAIL_PATTERN.search(combined)
        if m:
            info['email'] = m.group()

        m = self.PHONE_PATTERN.search(combined)
        if m and sum(c.isdigit() for c in m.group()) >= 7:
            info['phone'] = m.group().strip()

        m = self.LINKEDIN_PATTERN.search(combined)
        if m:
            info['linkedin'] = f"linkedin.com/in/{m.group(1)}"

        m = self.GITHUB_PATTERN.search(combined)
        if m:
            info['github'] = f"github.com/{m.group(1)}"

        address_kw = ['jl.', 'jl ', 'jalan', 'street', 'st.', 'alamat',
                       'address', 'kota', 'city', 'kec.', 'kel.']
        for line in header_lines:
            if any(kw in line.lower() for kw in address_kw):
                info['address'] = line.strip()
                break

        return info

    def _extract_name(self, header_lines: list) -> str | None:
        """Ekstrak nama dari header (biasanya baris pertama)."""
        for line in header_lines[:3]:
            line = line.strip()
            if not line:
                continue
            if self.EMAIL_PATTERN.search(line):
                continue
            if self.PHONE_PATTERN.search(line) and \
               sum(c.isdigit() for c in line) > len(line) * 0.4:
                continue
            if re.match(r'^https?://', line):
                continue
            if len(line) > 60:
                continue
            return line
        return None

    # ──────────────────────────────────────────────
    # Experience Parser
    # ──────────────────────────────────────────────

    def _parse_experience(self, lines: list) -> list:
        """Parse section yang mengandung entries dengan date range."""
        if not lines:
            return []

        experiences = []
        current = None
        pending_headers = []

        for line in lines:
            date_match = self._find_date(line)
            is_bullet = bool(self.BULLET_PATTERN.match(line))

            if date_match and not is_bullet:
                if current:
                    experiences.append(current)

                period = date_match.strip()
                remaining = line.replace(period, '').strip()
                remaining = re.sub(r'^[\s,\-–—|]+|[\s,\-–—|]+$', '', remaining)

                title = None
                company = None

                if pending_headers:
                    title = pending_headers[0]
                    if len(pending_headers) > 1:
                        company = pending_headers[1]
                elif remaining:
                    title = remaining
                    remaining = None

                if remaining and not company:
                    company = remaining
                elif remaining and not title:
                    title = remaining

                current = {
                    'title': title,
                    'company': company,
                    'period': period,
                    'details': [],
                }
                pending_headers = []

            elif is_bullet:
                detail = self._strip_bullet(line)
                if detail:
                    if current is not None:
                        current['details'].append(detail)
                    elif experiences:
                        experiences[-1]['details'].append(detail)

            else:
                clean = line.strip()
                if not clean:
                    continue
                if current is not None and current.get('period'):
                    current['details'].append(clean)
                else:
                    pending_headers.append(clean)

        if pending_headers and not current:
            current = {
                'title': pending_headers[0] if pending_headers else None,
                'company': pending_headers[1] if len(pending_headers) > 1 else None,
                'period': None,
                'details': pending_headers[2:] if len(pending_headers) > 2 else [],
            }

        if current:
            experiences.append(current)

        return experiences

    # ──────────────────────────────────────────────
    # Education Parser
    # ──────────────────────────────────────────────

    def _parse_education(self, lines: list) -> list:
        """Parse section pendidikan."""
        if not lines:
            return []

        educations = []
        current = None

        for line in lines:
            has_degree = bool(self.DEGREE_PATTERN.search(line))
            date_match = self._find_date(line)
            is_bullet = bool(self.BULLET_PATTERN.match(line))

            if is_bullet:
                detail = self._strip_bullet(line)
                if detail:
                    if current:
                        current['details'].append(detail)
                    elif educations:
                        educations[-1]['details'].append(detail)
                continue

            if has_degree and current is not None and not current.get('degree'):
                deg = self.DEGREE_PATTERN.search(line)
                current['degree'] = deg.group()
                remaining = line.replace(deg.group(), '')
                if date_match:
                    remaining = remaining.replace(date_match, '')
                    if not current.get('period'):
                        current['period'] = date_match.strip()
                remaining = re.sub(r'^[\s,\-–—|]+|[\s,\-–—|]+$', '', remaining)
                if remaining and not current.get('field_of_study'):
                    current['field_of_study'] = remaining
                continue

            if date_match and not is_bullet:
                period = date_match.strip()
                if current and not current.get('period'):
                    current['period'] = period
                    continue
                else:
                    if current:
                        educations.append(current)
                    deg = self.DEGREE_PATTERN.search(line)
                    current = {
                        'institution': None,
                        'degree': deg.group() if deg else None,
                        'field_of_study': None,
                        'period': period,
                        'details': [],
                    }
                    continue

            if has_degree and (current is None or current.get('degree')):
                if current:
                    educations.append(current)
                deg = self.DEGREE_PATTERN.search(line)
                remaining = line.replace(deg.group(), '').strip()
                remaining = re.sub(r'^[\s,\-–—|]+|[\s,\-–—|]+$', '', remaining)
                current = {
                    'institution': None,
                    'degree': deg.group(),
                    'field_of_study': remaining if remaining else None,
                    'period': None,
                    'details': [],
                }
                continue

            clean = line.strip()
            if not clean:
                continue

            if current is None:
                current = {
                    'institution': clean,
                    'degree': None,
                    'field_of_study': None,
                    'period': None,
                    'details': [],
                }
            elif not current.get('institution'):
                current['institution'] = clean
            elif current.get('period'):
                current['details'].append(clean)
            else:
                if not current.get('field_of_study') and len(clean) < 60:
                    current['field_of_study'] = clean
                else:
                    current['details'].append(clean)

        if current:
            educations.append(current)

        return educations

    # ──────────────────────────────────────────────
    # Skills Parser
    # ──────────────────────────────────────────────

    def _parse_skills(self, lines: list) -> list:
        """Parse section skills (categorized atau list)."""
        if not lines:
            return []

        skills = []
        for line in lines:
            clean = self._strip_bullet(line)
            if not clean:
                continue

            colon_match = re.match(r'^(.{1,40}?)\s*:\s+(.+)$', clean)
            if colon_match:
                category = colon_match.group(1).strip()
                description = colon_match.group(2).strip()
                if ',' in description:
                    items = [s.strip() for s in description.split(',') if s.strip()]
                    skills.append({'category': category, 'items': items})
                else:
                    skills.append({'category': category, 'items': [description]})
                continue

            skills.append(clean)

        return skills

    # ──────────────────────────────────────────────
    # Generic List Parser
    # ──────────────────────────────────────────────

    def _parse_list(self, lines: list) -> list:
        """Parse sebagai list sederhana."""
        if not lines:
            return []
        return [self._strip_bullet(l) for l in lines if self._strip_bullet(l)]

    # ══════════════════════════════════════════════
    # Helpers
    # ══════════════════════════════════════════════

    def _find_date(self, line: str) -> str | None:
        """Cari date range dalam baris."""
        m = self.DATE_RANGE_PATTERN.search(line)
        if m:
            return m.group()
        m = self.ID_DATE_RANGE_PATTERN.search(line)
        if m:
            return m.group()
        m = self.YEAR_RANGE_PATTERN.search(line)
        if m:
            return m.group()
        return None

    def _strip_bullet(self, line: str) -> str:
        """Hapus bullet point dari awal baris."""
        return self.BULLET_PATTERN.sub('', line).strip()

    @staticmethod
    def _to_snake_case(text: str) -> str:
        """Convert header text ke snake_case untuk JSON key."""
        # Lowercase, ganti spasi/dash/special chars dengan underscore
        s = text.strip().lower()
        s = re.sub(r'[^a-z0-9\s]', '', s)
        s = re.sub(r'\s+', '_', s)
        s = re.sub(r'_+', '_', s)
        s = s.strip('_')
        return s
