import re
import pdfplumber


class CVParserService:
    """
    Service untuk mengekstrak data CV dari file PDF menggunakan pdfplumber.
    Mendukung format CV internasional (EN) dan Indonesia (ID).

    Standar section internasional:
    Contact → Summary → Experience → Education → Skills →
    Certifications → Awards → Languages → Projects → Organizations → References
    """

    # ──────────────────────────────────────────────
    # Section header keywords (lowercase)
    # Setiap section punya list keyword yang bisa match.
    # ──────────────────────────────────────────────
    SECTION_KEYWORDS = {
        'summary': [
            'summary', 'professional summary', 'objective',
            'career objective', 'about me', 'profile summary', 'profile',
            # ID
            'ringkasan', 'tentang saya', 'ikhtisar', 'profil',
        ],
        'experience': [
            'experience', 'work experience', 'professional experience',
            'employment history', 'work history', 'career history',
            'internship', 'internships', 'work experience and internship',
            # ID
            'pengalaman', 'pengalaman kerja', 'pengalaman kerja dan magang',
            'pengalaman magang', 'riwayat pekerjaan', 'riwayat kerja',
            'pengalaman profesional',
        ],
        'education': [
            'education', 'academic', 'academic background',
            'educational background', 'qualifications',
            # ID
            'pendidikan', 'riwayat pendidikan',
            'latar belakang pendidikan',
        ],
        'skills': [
            'skills', 'technical skills', 'core competencies',
            'competencies', 'key skills', 'areas of expertise',
            'soft skills', 'hard skills', 'soft skill', 'hard skill',
            # ID
            'keahlian', 'kemampuan', 'keterampilan',
        ],
        'certifications': [
            'certifications', 'certification', 'certificates',
            'certificate', 'licenses', 'license',
            'professional certifications', 'training',
            'certifications and training',
            # ID
            'sertifikasi', 'sertifikat', 'lisensi',
            'sertifikat dan pelatihan', 'pelatihan',
        ],
        'awards': [
            'awards', 'award', 'honors', 'honor',
            'achievements', 'accomplishments',
            'honors and awards', 'awards and honors',
            # ID
            'penghargaan', 'prestasi',
            'penghargaan dan penghormatan',
        ],
        'languages': [
            'languages', 'language', 'language skills',
            # ID
            'bahasa', 'kemampuan bahasa',
        ],
        'projects': [
            'projects', 'project', 'personal projects', 'key projects',
            # ID
            'proyek',
        ],
        'organizations': [
            'organizations', 'organization', 'memberships',
            'membership', 'affiliations', 'activities',
            'extracurricular', 'leadership',
            'volunteer', 'volunteering',
            'organization experience', 'organization activities',
            'organizational experience', 'organizational',
            # ID
            'organisasi', 'keanggotaan',
            'pengalaman organisasi', 'organisasi dan keanggotaan',
            'kegiatan organisasi',
        ],
        'references': [
            'references', 'reference',
            # ID
            'referensi',
        ],
        'additional': [
            'additional', 'additional information', 'others', 'other',
            # ID
            'tambahan', 'informasi tambahan', 'lainnya',
        ],
        'personal_info': [
            'personal info', 'personal information',
            'personal details', 'personal data',
            # ID
            'data diri', 'data pribadi', 'informasi pribadi', 'biodata',
        ],
    }

    # Precompile: buat lookup set dari semua keywords (normalized)
    _section_lookup = {}  # keyword_normalized -> section_name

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

    # Pattern bulan Indonesia: April-Juli 2021, Oktober-November 2022
    ID_DATE_RANGE_PATTERN = re.compile(
        r'(\b(?:Januari|Februari|Maret|April|Mei|Juni|Juli|Agustus|'
        r'September|Oktober|November|Desember)'
        r'\s*[-–—]\s*'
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

    # Max panjang baris untuk dianggap section header
    MAX_HEADER_LENGTH = 55

    def __init__(self):
        self.raw_text = ""
        self.lines = []
        self.tables = []
        self._build_section_lookup()

    def _build_section_lookup(self):
        """Bangun lookup dict dari keywords ke section names."""
        if CVParserService._section_lookup:
            return
        for section, keywords in self.SECTION_KEYWORDS.items():
            for kw in keywords:
                normalized = self._normalize(kw)
                CVParserService._section_lookup[normalized] = section

    @staticmethod
    def _normalize(text: str) -> str:
        """Normalize text: lowercase, strip, collapse whitespace."""
        return re.sub(r'\s+', ' ', text.strip().lower())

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

    def _merge_continuation_lines(self, lines: list) -> list:
        """
        Gabungkan baris lanjutan yang terpotong oleh PDF.
        Dua skenario utama:
        1. Baris dimulai huruf kecil (jelas lanjutan)
        2. Baris pendek tanpa bullet/date yang prev-nya tidak diakhiri titik
           (PDF wrapping, contoh: "...Kalimantan" -> "Timur dan Bali")
        """
        if not lines:
            return []

        merged = [lines[0]]

        for i in range(1, len(lines)):
            current = lines[i]
            prev = merged[-1]

            # Jangan merge jika current adalah section header
            if self._match_section_header(current):
                merged.append(current)
                continue

            is_bullet = bool(self.BULLET_PATTERN.match(current))
            has_date = bool(self._find_date(current))
            prev_unfinished = not prev.rstrip().endswith(('.', '!', '?', ':', ')'))
            prev_is_header = bool(self._match_section_header(prev))

            # Skenario 1: huruf kecil di awal = pasti lanjutan
            if (current[0].islower() and not is_bullet and
                    prev_unfinished and not prev_is_header):
                merged[-1] = prev + ' ' + current
                continue

            # Skenario 2: prev belum selesai (tidak ada titik), prev adalah bullet point, 
            # dan current BUKAN bullet / BUKAN date / BUKAN header.
            # Batasi: gabungan tidak boleh terlalu panjang (max 200 char)
            combined_len = len(prev) + len(current) + 1
            if (not is_bullet and not has_date and prev_unfinished and
                    not prev_is_header and bool(self.BULLET_PATTERN.match(prev))
                    and combined_len < 200):
                merged[-1] = prev + ' ' + current
                continue

            merged.append(current)

        return merged

    # ══════════════════════════════════════════════
    # Section Identification
    # ══════════════════════════════════════════════

    def _identify_sections(self) -> dict:
        """
        Identifikasi sections berdasarkan keyword lookup.
        Hanya baris pendek (< MAX_HEADER_LENGTH) yang dianggap header.
        Jika section yang sama muncul lagi (misal SOFT SKILL lalu HARD SKILL
        keduanya map ke 'skills'), inject marker __SUBSECTION__:header_text.
        """
        sections = {}
        current_section = 'header'
        sections[current_section] = []

        for line in self.lines:
            section = self._match_section_header(line)
            if section:
                if section in sections and section != current_section:
                    # Re-entering same section — inject subsection marker
                    cleaned = self._clean_header(line)
                    sections[section].append(f'__SUBSECTION__:{cleaned}')
                current_section = section
                if current_section not in sections:
                    sections[current_section] = []
            else:
                sections.setdefault(current_section, []).append(line)

        return sections

    def _match_section_header(self, line: str) -> str | None:
        """
        Cek apakah sebuah baris adalah section header.
        Return nama section jika match, None jika bukan header.
        """
        # Header tidak boleh terlalu panjang
        cleaned = self._clean_header(line)
        if not cleaned or len(cleaned) > self.MAX_HEADER_LENGTH:
            return None

        # Jangan anggap baris dengan bullet sebagai header
        if self.BULLET_PATTERN.match(line):
            return None

        normalized = self._normalize(cleaned)

        # Exact match dulu (paling akurat)
        if normalized in self._section_lookup:
            return self._section_lookup[normalized]

        # Partial match: cek apakah normalized dimulai dengan keyword
        # Sortir keywords dari paling panjang supaya match paling spesifik dulu
        for keyword, section in sorted(
            self._section_lookup.items(),
            key=lambda x: len(x[0]),
            reverse=True
        ):
            if normalized.startswith(keyword) or keyword in normalized:
                return section

        return None

    def _clean_header(self, line: str) -> str:
        """Bersihkan line dari karakter dekoratif."""
        cleaned = re.sub(r'^[\s\-=_*#|:▪►●]+', '', line)
        cleaned = re.sub(r'[\s\-=_*#|:▪►●]+$', '', cleaned)
        return cleaned.strip()

    # ══════════════════════════════════════════════
    # Structured Data Building
    # ══════════════════════════════════════════════

    def _build_structured_data(self, sections: dict) -> dict:
        """Bangun output JSON terstruktur sesuai standar internasional."""
        result = {
            'personal_info': self._parse_personal_info(
                sections.get('header', []),
                sections.get('personal_info', [])
            ),
            'summary': self._parse_summary(sections.get('summary', [])),
            'experience': self._parse_experience(sections.get('experience', [])),
            'education': self._parse_education(sections.get('education', [])),
            'skills': self._parse_skills(sections.get('skills', [])),
            'certifications': self._parse_list_section(
                sections.get('certifications', [])
            ),
            'awards': self._parse_list_section(sections.get('awards', [])),
            'languages': self._parse_list_section(sections.get('languages', [])),
            'projects': self._parse_projects(sections.get('projects', [])),
            'organizations': self._parse_experience(
                sections.get('organizations', [])
            ),
            'references': self._parse_list_section(
                sections.get('references', [])
            ),
            'additional': self._parse_list_section(
                sections.get('additional', [])
            ),
            'raw_text': self.raw_text,
        }

        # Hapus section kosong kecuali personal_info & raw_text
        cleaned = {}
        for key, value in result.items():
            if key in ('personal_info', 'raw_text'):
                cleaned[key] = value
            elif isinstance(value, list) and len(value) > 0:
                cleaned[key] = value
            elif isinstance(value, str) and value.strip():
                cleaned[key] = value
            elif isinstance(value, dict) and any(v for v in value.values()):
                cleaned[key] = value

        return cleaned

    # ──────────────────────────────────────────────
    # Personal Info
    # ──────────────────────────────────────────────

    def _parse_personal_info(self, header_lines: list, info_lines: list) -> dict:
        """Parse informasi personal dari header."""
        all_lines = header_lines + info_lines
        combined = ' '.join(all_lines)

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

        address_kw = [
            'jl.', 'jl ', 'jalan', 'street', 'st.', 'alamat',
            'address', 'kota', 'city', 'kec.', 'kel.',
        ]
        for line in all_lines:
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
    # Summary
    # ──────────────────────────────────────────────

    def _parse_summary(self, lines: list) -> str:
        if not lines:
            return ""
        return ' '.join(self._strip_bullet(l) for l in lines)

    # ──────────────────────────────────────────────
    # Experience (juga dipakai untuk Organizations)
    # ──────────────────────────────────────────────

    def _parse_experience(self, lines: list) -> list:
        """
        Parse pengalaman kerja / organisasi.
        Strategi: kumpulkan baris non-bullet sebagai header (title/company),
        saat baris date ditemukan, buat entry. Bullet = details.
        """
        if not lines:
            return []

        experiences = []
        current = None
        pending_headers = []

        for line in lines:
            date_match = self._find_date(line)
            is_bullet = bool(self.BULLET_PATTERN.match(line))

            if date_match and not is_bullet:
                # Simpan entry sebelumnya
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

            elif is_bullet and current is not None:
                detail = self._strip_bullet(line)
                if detail:
                    current['details'].append(detail)

            elif is_bullet and current is None:
                if experiences:
                    detail = self._strip_bullet(line)
                    if detail:
                        experiences[-1]['details'].append(detail)

            elif not is_bullet:
                clean = line.strip()
                if not clean:
                    continue

                if current is not None and current.get('period'):
                    # Sudah ada entry lengkap, ini header baru
                    if len(clean) < 120:
                        pending_headers.append(clean)
                    else:
                        current['details'].append(clean)
                else:
                    pending_headers.append(clean)

        # Flush sisa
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
    # Education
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

            # Degree ditemukan → merge ke current atau buat baru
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

            # Date line → merge atau buat baru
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

            # Baris biasa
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
                if len(clean) < 80:
                    educations.append(current)
                    current = {
                        'institution': clean,
                        'degree': None,
                        'field_of_study': None,
                        'period': None,
                        'details': [],
                    }
                else:
                    current['details'].append(clean)
            else:
                if not current.get('field_of_study') and len(clean) < 60:
                    current['field_of_study'] = clean
                else:
                    current['details'].append(clean)

        if current:
            educations.append(current)

        return educations

    def _parse_skills(self, lines: list) -> list:
        """
        Parse skills. Mendukung format:
        1. Categorized: "Programming: Python, JavaScript, Go"
        2. Soft skill: "Ketelitian : Mampu bekerja dengan akurasi tinggi..."
        3. Hard skill list: "- Ms. Office (Word, PowerPoint, Excel)"
        4. Subsection markers: __SUBSECTION__:HARD SKILL
        """
        if not lines:
            return []

        skills = []
        current_group = None

        for line in lines:
            # Handle subsection marker
            if line.startswith('__SUBSECTION__:'):
                group_name = line.split(':', 1)[1].strip()
                current_group = group_name
                continue

            clean = self._strip_bullet(line)
            if not clean:
                continue

            # Format "Category : Description" (soft skill style)
            # Hanya match jika category < 40 char (bukan kalimat panjang)
            colon_match = re.match(r'^(.{1,40}?)\s*:\s+(.+)$', clean)
            if colon_match:
                category = colon_match.group(1).strip()
                description = colon_match.group(2).strip()
                skills.append({
                    'category': category,
                    'items': [description],
                })
                continue

            # Format "Category: item1, item2, item3" (technical skill style)
            if ':' in clean:
                parts = clean.split(':', 1)
                category = parts[0].strip()
                if len(category) < 40 and ',' in parts[1]:
                    items = [s.strip() for s in parts[1].split(',') if s.strip()]
                    if items:
                        skills.append({'category': category, 'items': items})
                        continue

            # Simple item (hard skill) — jangan split comma di dalam parenthesis
            skills.append(clean)

        return skills

    # ──────────────────────────────────────────────
    # Projects
    # ──────────────────────────────────────────────

    def _parse_projects(self, lines: list) -> list:
        if not lines:
            return []

        projects = []
        current = None

        for line in lines:
            is_bullet = bool(self.BULLET_PATTERN.match(line))
            clean = self._strip_bullet(line)

            if not is_bullet and clean and len(clean) < 80:
                if current:
                    projects.append(current)
                current = {'name': clean, 'details': []}
            elif current and clean:
                current['details'].append(clean)
            elif not current and clean:
                current = {'name': clean, 'details': []}

        if current:
            projects.append(current)
        return projects

    # ──────────────────────────────────────────────
    # Generic List
    # ──────────────────────────────────────────────

    def _parse_list_section(self, lines: list) -> list:
        if not lines:
            return []
        return [
            self._strip_bullet(l)
            for l in lines
            if self._strip_bullet(l)
        ]

    # ══════════════════════════════════════════════
    # Helpers
    # ══════════════════════════════════════════════

    def _find_date(self, line: str) -> str | None:
        """Cari date range dalam sebuah baris. Return matched string atau None."""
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
        return self.BULLET_PATTERN.sub('', line).strip()
