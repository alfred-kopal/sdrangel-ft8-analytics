# Python Module Reference

This reference is generated from the Python source files
of SDRangel FT8 Analytics.

The linked source files are authoritative.

## Reading this reference

- Module descriptions use the first line of each module docstring.
- Source links point directly to the corresponding definitions.
- Optional parameters use `=...` to omit concrete default values.
- Type annotations are omitted from the compact signatures.
- A dash indicates that no description is available.
- Internal imports are determined by static source analysis.
- Dynamically resolved imports may be absent.
- Private and nested definitions are included for maintenance.

## Project inventory

| Component | Modules | Lines | Functions | Methods | Nested | Classes |
|---|---:|---:|---:|---:|---:|---:|
| FT8 V1 and shared components | 13 | 1646 | 31 | 4 | 4 | 1 |
| FT8 V2 | 20 | 6151 | 103 | 20 | 1 | 4 |
| SDRangel Build Manager | 2 | 538 | 25 | 0 | 0 | 0 |
| SDRangel Dependency Manager | 5 | 930 | 25 | 0 | 0 | 0 |
| Web dashboard tools | 1 | 199 | 3 | 0 | 0 | 0 |
| Project maintenance | 1 | 571 | 11 | 5 | 0 | 1 |
| **Total** | **42** | **10035** | **198** | **29** | **5** | **6** |

## Documentation coverage

| Item | Documented | Total | Coverage |
|---|---:|---:|---:|
| Modules | 42 | 42 | 100.0% |
| Functions, methods and classes | 49 | 238 | 20.6% |

## Module index

| Module | Purpose |
|---|---|
| [`ft8_aggregate.py`](../ft8_aggregate.py) | Incremental, transaction-safe FT8 reception aggregation. |
| [`ft8_auto.py`](../ft8_auto.py) | Run the FT8 importer only when SDRangel FT8 logging is active. |
| [`ft8_config.py`](../ft8_config.py) | Central configuration for SDRangel FT8 Analytics. |
| [`ft8_country.py`](../ft8_country.py) | Resolve amateur-radio callsigns to CTY.DAT entities. |
| [`ft8_country_aggregate.py`](../ft8_country_aggregate.py) | Incremental country/callsign aggregation for SDRangel FT8. |
| [`ft8_country_period_mqtt.py`](../ft8_country_period_mqtt.py) | Build bounded MQTT payloads for FT8 DXCC period statistics. |
| [`ft8_country_periods.py`](../ft8_country_periods.py) | Incremental daily FT8 statistics by DXCC entity and callsign. |
| [`ft8_country_publish.py`](../ft8_country_publish.py) | Publish consistent, retained DXCC period snapshots via MQTT. |
| [`ft8_country_stats.py`](../ft8_country_stats.py) | Calculate FT8 reception statistics by CTY.DAT entity. |
| [`ft8_cty_update.py`](../ft8_cty_update.py) | Update CTY.DAT safely from the maintained upstream mirror. |
| [`ft8_import.py`](../ft8_import.py) | SDRangel FT8 importer: preserve raw log records and parsed metadata. |
| [`ft8_mqtt.py`](../ft8_mqtt.py) | Prepare consolidated FT8 reception statistics for MQTT/Home Assistant. |
| [`ft8_publish.py`](../ft8_publish.py) | Publish FT8 statistics to Home Assistant via MQTT Discovery. |
| [`ft8_v2_aggregate.py`](../ft8_v2_aggregate.py) | Geographic reception aggregation for FT8 Analytics V2. |
| [`ft8_v2_backup.py`](../ft8_v2_backup.py) | Create and verify a consistent SQLite V2 online backup. |
| [`ft8_v2_buffer.py`](../ft8_v2_buffer.py) | Double-buffered MQTT snapshot publication for FT8 V2. |
| [`ft8_v2_crc.py`](../ft8_v2_crc.py) | CRC-14 validation for FT8/FT4 raw telegrams. |
| [`ft8_v2_decode.py`](../ft8_v2_decode.py) | Independent FT8/FT4 payload interpretation. |
| [`ft8_v2_decode_schema.py`](../ft8_v2_decode_schema.py) | Persistent callsign index and decoder dependencies. |
| [`ft8_v2_geo.py`](../ft8_v2_geo.py) | Maidenhead locator geometry for FT8 Analytics V2. |
| [`ft8_v2_ha_discovery.py`](../ft8_v2_ha_discovery.py) | Home Assistant MQTT Discovery for FT8 Analytics V2. |
| [`ft8_v2_hardware.py`](../ft8_v2_hardware.py) | Receiver and antenna registration for FT8 Analytics V2. |
| [`ft8_v2_import.py`](../ft8_v2_import.py) | Incremental FT8/FT4 raw telegram importer V2. |
| [`ft8_v2_init.py`](../ft8_v2_init.py) | Initialize the FT8/FT4 V2 raw telegram database. |
| [`ft8_v2_lock.py`](../ft8_v2_lock.py) | Exclusive publisher lock for FT8 Analytics V2. |
| [`ft8_v2_migrate.py`](../ft8_v2_migrate.py) | Transactional SQLite migrations for database schemas 2, 3 and 4. |
| [`ft8_v2_mqtt.py`](../ft8_v2_mqtt.py) | Confirmed MQTT transport for FT8 Analytics V2. |
| [`ft8_v2_process.py`](../ft8_v2_process.py) | Incremental, transactional FT8 V2 payload processing. |
| [`ft8_v2_publish.py`](../ft8_v2_publish.py) | Consistent MQTT snapshots for FT8 Analytics V2. |
| [`ft8_v2_publish_controller.py`](../ft8_v2_publish_controller.py) | Publication controller for FT8 Analytics V2. |
| [`ft8_v2_quality.py`](../ft8_v2_quality.py) | Reception and decoder quality statistics for FT8 V2. |
| [`ft8_v2_quality_publish.py`](../ft8_v2_quality_publish.py) | Publish FT8 V2 processing quality statistics. |
| [`ft8_v2_scheduler.py`](../ft8_v2_scheduler.py) | Central publication scheduler for FT8 Analytics V2. |
| [`tools/sdrangel-build/build_manager.py`](../tools/sdrangel-build/build_manager.py) | SDRangel Build Manager: isolated, pinned builds; never deploys. |
| [`tools/sdrangel-build/initialize_profile.py`](../tools/sdrangel-build/initialize_profile.py) | Register the pinned Linux reference profile using a local upstream checkout. |
| [`tools/sdrangel-build/dependencies/dependency_build.py`](../tools/sdrangel-build/dependencies/dependency_build.py) | Build pinned dependencies using isolated staging directories. |
| [`tools/sdrangel-build/dependencies/dependency_manager.py`](../tools/sdrangel-build/dependencies/dependency_manager.py) | Build and verify pinned SDRangel dependencies. |
| [`tools/sdrangel-build/dependencies/dependency_manifest.py`](../tools/sdrangel-build/dependencies/dependency_manifest.py) | Validate the SDRangel dependency manifest and inspect installations. |
| [`tools/sdrangel-build/dependencies/dependency_model.py`](../tools/sdrangel-build/dependencies/dependency_model.py) | Fetch and verify the pinned RNNoise model archive. |
| [`tools/sdrangel-build/dependencies/dependency_source.py`](../tools/sdrangel-build/dependencies/dependency_source.py) | Fetch pinned dependency sources and verify local patches. |
| [`web/v2/install_vendor.py`](../web/v2/install_vendor.py) | Reproducible browser library installation for FT8 Analytics V2. |
| [`tools/generate_module_reference.py`](../tools/generate_module_reference.py) | Generate the Python module and interface reference for SDRangel FT8 Analytics. |

## FT8 V1 and shared components

### `ft8_aggregate.py`

Incremental, transaction-safe FT8 reception aggregation.

[View source](../ft8_aggregate.py)

| Kind | Definition | Description |
|---|---|---|
| Function | [`aggregate()`](../ft8_aggregate.py#L24) | - |

### `ft8_auto.py`

Run the FT8 importer only when SDRangel FT8 logging is active.

[View source](../ft8_auto.py)

**Internal imports**

[`ft8_config.py`](../ft8_config.py)

| Kind | Definition | Description |
|---|---|---|
| Function | [`api_get(endpoint)`](../ft8_auto.py#L15) | - |
| Function | [`main()`](../ft8_auto.py#L20) | - |

### `ft8_config.py`

Central configuration for SDRangel FT8 Analytics.

[View source](../ft8_config.py)

No function or class definitions.

### `ft8_country.py`

Resolve amateur-radio callsigns to CTY.DAT entities.

[View source](../ft8_country.py)

| Kind | Definition | Description |
|---|---|---|
| Class | [`CountryDatabase`](../ft8_country.py#L13) | - |
| Method | [`CountryDatabase.__init__(self, path=...)`](../ft8_country.py#L14) | - |
| Method | [`CountryDatabase._load(self, path)`](../ft8_country.py#L20) | - |
| Method | [`CountryDatabase._prefix_lookup(self, call)`](../ft8_country.py#L62) | Return the longest matching CTY.DAT prefix. |
| Method | [`CountryDatabase.lookup(self, callsign)`](../ft8_country.py#L70) | Resolve a callsign, including common portable designators. |
| Nested function | [`CountryDatabase.lookup.geographic(part)`](../ft8_country.py#L93) | - |

### `ft8_country_aggregate.py`

Incremental country/callsign aggregation for SDRangel FT8.

[View source](../ft8_country_aggregate.py)

**Internal imports**

[`ft8_country.py`](../ft8_country.py), [`ft8_country_stats.py`](../ft8_country_stats.py)

| Kind | Definition | Description |
|---|---|---|
| Function | [`fingerprint()`](../ft8_country_aggregate.py#L34) | Track CTY data and both classification implementations. |
| Function | [`aggregate()`](../ft8_country_aggregate.py#L48) | - |

### `ft8_country_period_mqtt.py`

Build bounded MQTT payloads for FT8 DXCC period statistics.

[View source](../ft8_country_period_mqtt.py)

**Internal imports**

[`ft8_config.py`](../ft8_config.py), [`ft8_country.py`](../ft8_country.py), [`ft8_v2_decode.py`](../ft8_v2_decode.py)

| Kind | Definition | Description |
|---|---|---|
| Function | [`country_database()`](../ft8_country_period_mqtt.py#L25) | Load the local CTY.DAT database once per process. |
| Function | [`resolve_country(call)`](../ft8_country_period_mqtt.py#L31) | Resolve a plausible sender callsign to its CTY entity. |
| Function | [`encode(value)`](../ft8_country_period_mqtt.py#L49) | - |
| Function | [`periods(now=...)`](../ft8_country_period_mqtt.py#L55) | - |
| Function | [`collect(db, start, end)`](../ft8_country_period_mqtt.py#L69) | Aggregate historical and native FT8 senders by CTY entity. |
| Function | [`split_payload(period, start, end, countries)`](../ft8_country_period_mqtt.py#L124) | Split without dropping countries or exceeding MQTT payload size. |
| Nested function | [`split_payload.package(items, index)`](../ft8_country_period_mqtt.py#L129) | - |
| Function | [`build_messages(now=...)`](../ft8_country_period_mqtt.py#L161) | - |

### `ft8_country_periods.py`

Incremental daily FT8 statistics by DXCC entity and callsign.

[View source](../ft8_country_periods.py)

**Internal imports**

[`ft8_country.py`](../ft8_country.py), [`ft8_country_stats.py`](../ft8_country_stats.py)

| Kind | Definition | Description |
|---|---|---|
| Function | [`fingerprint()`](../ft8_country_periods.py#L41) | Invalidate aggregate when country data or parsing rules change. |
| Function | [`aggregate()`](../ft8_country_periods.py#L55) | - |

### `ft8_country_publish.py`

Publish consistent, retained DXCC period snapshots via MQTT.

[View source](../ft8_country_publish.py)

**Internal imports**

[`ft8_config.py`](../ft8_config.py), [`ft8_country_period_mqtt.py`](../ft8_country_period_mqtt.py)

| Kind | Definition | Description |
|---|---|---|
| Function | [`mqtt_publish(topic, payload)`](../ft8_country_publish.py#L19) | - |
| Function | [`current_slot(period)`](../ft8_country_publish.py#L35) | Read the retained manifest to determine the inactive slot. |
| Function | [`make_chunks(period, start, end, countries, snapshot)`](../ft8_country_publish.py#L66) | Build size-bounded chunks with an explicit snapshot identifier. |
| Nested function | [`make_chunks.package(items, index)`](../ft8_country_publish.py#L71) | - |
| Function | [`prepare()`](../ft8_country_publish.py#L101) | Read all periods from one consistent SQLite snapshot. |
| Function | [`publish_period(period, data)`](../ft8_country_publish.py#L129) | - |
| Function | [`main()`](../ft8_country_publish.py#L158) | - |

### `ft8_country_stats.py`

Calculate FT8 reception statistics by CTY.DAT entity.

[View source](../ft8_country_stats.py)

**Internal imports**

[`ft8_country.py`](../ft8_country.py)

| Kind | Definition | Description |
|---|---|---|
| Function | [`valid_call(value)`](../ft8_country_stats.py#L14) | Perform basic syntax checks on a decoded callsign. |
| Function | [`sender(message)`](../ft8_country_stats.py#L26) | Extract the transmitting callsign from common FT8 messages. |
| Function | [`collect_country_stats()`](../ft8_country_stats.py#L50) | Read reception data and group it by CTY.DAT entity. |

### `ft8_cty_update.py`

Update CTY.DAT safely from the maintained upstream mirror.

[View source](../ft8_cty_update.py)

| Kind | Definition | Description |
|---|---|---|
| Function | [`digest(data)`](../ft8_cty_update.py#L16) | - |
| Function | [`validate(data)`](../ft8_cty_update.py#L20) | - |
| Function | [`main()`](../ft8_cty_update.py#L31) | - |

### `ft8_import.py`

SDRangel FT8 importer: preserve raw log records and parsed metadata.

[View source](../ft8_import.py)

**Internal imports**

[`ft8_config.py`](../ft8_config.py)

| Kind | Definition | Description |
|---|---|---|
| Function | [`decode_line(data)`](../ft8_import.py#L65) | - |
| Function | [`main()`](../ft8_import.py#L90) | - |

### `ft8_mqtt.py`

Prepare consolidated FT8 reception statistics for MQTT/Home Assistant.

[View source](../ft8_mqtt.py)

**Internal imports**

[`ft8_config.py`](../ft8_config.py), [`ft8_v2_decode.py`](../ft8_v2_decode.py)

| Kind | Definition | Description |
|---|---|---|
| Function | [`collect_stats(now=...)`](../ft8_mqtt.py#L20) | Collect accepted historical and native FT8 receptions in UTC. |
| Nested function | [`collect_stats.utc_text(value)`](../ft8_mqtt.py#L40) | - |

### `ft8_publish.py`

Publish FT8 statistics to Home Assistant via MQTT Discovery.

[View source](../ft8_publish.py)

**Internal imports**

[`ft8_config.py`](../ft8_config.py), [`ft8_mqtt.py`](../ft8_mqtt.py)

| Kind | Definition | Description |
|---|---|---|
| Function | [`publish(topic, payload)`](../ft8_publish.py#L33) | - |
| Function | [`main()`](../ft8_publish.py#L46) | - |

## FT8 V2

### `ft8_v2_aggregate.py`

Geographic reception aggregation for FT8 Analytics V2.

[View source](../ft8_v2_aggregate.py)

**Internal imports**

[`ft8_config.py`](../ft8_config.py), [`ft8_v2_decode.py`](../ft8_v2_decode.py), [`ft8_v2_geo.py`](../ft8_v2_geo.py)

| Kind | Definition | Description |
|---|---|---|
| Function | [`geometry(latitude, longitude, locator)`](../ft8_v2_aggregate.py#L32) | - |
| Function | [`distribution_entry(records, total)`](../ft8_v2_aggregate.py#L64) | - |
| Function | [`distance_distribution(records)`](../ft8_v2_aggregate.py#L86) | - |
| Function | [`bearing_distribution(records)`](../ft8_v2_aggregate.py#L110) | - |
| Function | [`selftest_distributions()`](../ft8_v2_aggregate.py#L153) | - |
| Function | [`aggregate(con, period, now=...)`](../ft8_v2_aggregate.py#L198) | - |
| Function | [`main()`](../ft8_v2_aggregate.py#L382) | - |

### `ft8_v2_backup.py`

Create and verify a consistent SQLite V2 online backup.

[View source](../ft8_v2_backup.py)

| Kind | Definition | Description |
|---|---|---|
| Function | [`database_schema_version(con)`](../ft8_v2_backup.py#L17) | - |
| Function | [`verify_backup_schema(database, manifest)`](../ft8_v2_backup.py#L38) | - |
| Function | [`sha256(path)`](../ft8_v2_backup.py#L62) | - |
| Function | [`rotate_backups(backup_root, config)`](../ft8_v2_backup.py#L68) | Retain the newest verified database backups. |
| Function | [`main()`](../ft8_v2_backup.py#L167) | - |

### `ft8_v2_buffer.py`

Double-buffered MQTT snapshot publication for FT8 V2.

[View source](../ft8_v2_buffer.py)

**Internal imports**

[`ft8_config.py`](../ft8_config.py), [`ft8_v2_publish.py`](../ft8_v2_publish.py)

| Kind | Definition | Description |
|---|---|---|
| Function | [`read_manifest(base)`](../ft8_v2_buffer.py#L20) | - |
| Function | [`publish_dataset(transport, base, dataset, reader=...)`](../ft8_v2_buffer.py#L50) | - |
| Class | [`MemoryTransport`](../ft8_v2_buffer.py#L145) | Offline retained MQTT simulation. |
| Method | [`MemoryTransport.__init__(self)`](../ft8_v2_buffer.py#L148) | - |
| Method | [`MemoryTransport.publish(self, topic, payload, retain=...)`](../ft8_v2_buffer.py#L153) | - |
| Method | [`MemoryTransport.read(self, base)`](../ft8_v2_buffer.py#L166) | - |
| Method | [`MemoryTransport.reconstruct(self, base)`](../ft8_v2_buffer.py#L170) | - |
| Function | [`selftest()`](../ft8_v2_buffer.py#L186) | - |
| Function | [`selftest_orphan_cleanup()`](../ft8_v2_buffer.py#L264) | - |

### `ft8_v2_crc.py`

CRC-14 validation for FT8/FT4 raw telegrams.

[View source](../ft8_v2_crc.py)

| Kind | Definition | Description |
|---|---|---|
| Function | [`crc14(payload)`](../ft8_v2_crc.py#L9) | Calculate CRC-14 over 77 payload bits plus five zero bits. |
| Function | [`validate_crc(bits, mode)`](../ft8_v2_crc.py#L24) | Return received CRC, calculated CRC and validation status. |
| Function | [`selftest()`](../ft8_v2_crc.py#L50) | - |

### `ft8_v2_decode.py`

Independent FT8/FT4 payload interpretation.

[View source](../ft8_v2_decode.py)

| Kind | Definition | Description |
|---|---|---|
| Function | [`message_type(payload)`](../ft8_v2_decode.py#L17) | - |
| Function | [`decode_grid15(value, reply)`](../ft8_v2_decode.py#L27) | - |
| Function | [`callsign_hash(callsign, width)`](../ft8_v2_decode.py#L101) | - |
| Function | [`decode_call28(value)`](../ft8_v2_decode.py#L120) | - |
| Function | [`selftest_callsigns()`](../ft8_v2_decode.py#L190) | - |
| Function | [`decode_standard(payload)`](../ft8_v2_decode.py#L238) | - |
| Function | [`selftest_standard()`](../ft8_v2_decode.py#L311) | - |
| Function | [`decode_call58(value)`](../ft8_v2_decode.py#L354) | - |
| Function | [`decode_type4(payload)`](../ft8_v2_decode.py#L391) | - |
| Function | [`selftest_type4()`](../ft8_v2_decode.py#L459) | - |
| Class | [`CallsignHashIndex`](../ft8_v2_decode.py#L498) | Collision-aware callsign hash index. |
| Method | [`CallsignHashIndex.__init__(self)`](../ft8_v2_decode.py#L503) | - |
| Method | [`CallsignHashIndex.add(self, callsign)`](../ft8_v2_decode.py#L507) | - |
| Method | [`CallsignHashIndex.add_message(self, message)`](../ft8_v2_decode.py#L539) | - |
| Method | [`CallsignHashIndex.resolve(self, width, value)`](../ft8_v2_decode.py#L566) | - |
| Function | [`selftest_hash_index()`](../ft8_v2_decode.py#L598) | - |
| Function | [`bits_value(payload, start, length)`](../ft8_v2_decode.py#L668) | - |
| Function | [`hash_field(value, width)`](../ft8_v2_decode.py#L672) | - |
| Function | [`base_result(payload, name)`](../ft8_v2_decode.py#L683) | - |
| Function | [`radix_text(value, alphabet, length)`](../ft8_v2_decode.py#L700) | - |
| Function | [`field_text(field)`](../ft8_v2_decode.py#L713) | - |
| Function | [`field_status(*fields)`](../ft8_v2_decode.py#L717) | - |
| Function | [`decode_free_text(payload)`](../ft8_v2_decode.py#L727) | - |
| Function | [`decode_telemetry(payload)`](../ft8_v2_decode.py#L744) | - |
| Function | [`decode_dxpedition(payload)`](../ft8_v2_decode.py#L755) | - |
| Function | [`decode_field_day(payload)`](../ft8_v2_decode.py#L784) | - |
| Function | [`decode_rtty_roundup(payload)`](../ft8_v2_decode.py#L834) | - |
| Function | [`decode_grid25(value)`](../ft8_v2_decode.py#L890) | - |
| Function | [`decode_eu_vhf(payload)`](../ft8_v2_decode.py#L909) | - |
| Function | [`selftest_extended_types()`](../ft8_v2_decode.py#L950) | - |
| Function | [`decode_payload(payload, hash_index=...)`](../ft8_v2_decode.py#L1027) | Decode payload and optionally attach hash candidates. |
| Function | [`selftest_dispatcher()`](../ft8_v2_decode.py#L1113) | - |
| Function | [`selftest()`](../ft8_v2_decode.py#L1178) | - |

### `ft8_v2_decode_schema.py`

Persistent callsign index and decoder dependencies.

[View source](../ft8_v2_decode_schema.py)

| Kind | Definition | Description |
|---|---|---|
| Function | [`initialize(database=...)`](../ft8_v2_decode_schema.py#L65) | - |

### `ft8_v2_geo.py`

Maidenhead locator geometry for FT8 Analytics V2.

[View source](../ft8_v2_geo.py)

| Kind | Definition | Description |
|---|---|---|
| Function | [`decode_locator(locator)`](../ft8_v2_geo.py#L14) | - |
| Function | [`distance_bearing(lat1, lon1, lat2, lon2)`](../ft8_v2_geo.py#L61) | - |
| Function | [`selftest_distance()`](../ft8_v2_geo.py#L106) | - |
| Function | [`locator_distance_bounds(latitude, longitude, locator)`](../ft8_v2_geo.py#L145) | - |
| Function | [`selftest_bounds()`](../ft8_v2_geo.py#L204) | - |
| Function | [`selftest()`](../ft8_v2_geo.py#L265) | - |

### `ft8_v2_ha_discovery.py`

Home Assistant MQTT Discovery for FT8 Analytics V2.

[View source](../ft8_v2_ha_discovery.py)

**Internal imports**

[`ft8_config.py`](../ft8_config.py), [`ft8_v2_lock.py`](../ft8_v2_lock.py), [`ft8_v2_mqtt.py`](../ft8_v2_mqtt.py), [`ft8_v2_publish.py`](../ft8_v2_publish.py)

| Kind | Definition | Description |
|---|---|---|
| Function | [`value_template(path)`](../ft8_v2_ha_discovery.py#L76) | - |
| Function | [`prepare_discovery()`](../ft8_v2_ha_discovery.py#L95) | - |
| Function | [`main()`](../ft8_v2_ha_discovery.py#L154) | - |

### `ft8_v2_hardware.py`

Receiver and antenna registration for FT8 Analytics V2.

[View source](../ft8_v2_hardware.py)

**Internal imports**

[`ft8_config.py`](../ft8_config.py)

| Kind | Definition | Description |
|---|---|---|
| Function | [`parse_utc(value)`](../ft8_v2_hardware.py#L12) | - |
| Function | [`within_period(timestamp, period)`](../ft8_v2_hardware.py#L19) | - |
| Function | [`validate_hardware(config)`](../ft8_v2_hardware.py#L27) | - |
| Function | [`register_hardware(con, config)`](../ft8_v2_hardware.py#L152) | - |
| Function | [`resolve_hardware(config, station_id, channel, *, schema_version=..., timestamp=..., hardware_type=..., hardware_serial=..., source_file=...)`](../ft8_v2_hardware.py#L242) | - |
| Function | [`main()`](../ft8_v2_hardware.py#L320) | - |

### `ft8_v2_import.py`

Incremental FT8/FT4 raw telegram importer V2.

[View source](../ft8_v2_import.py)

**Internal imports**

[`ft8_config.py`](../ft8_config.py), [`ft8_v2_crc.py`](../ft8_v2_crc.py), [`ft8_v2_hardware.py`](../ft8_v2_hardware.py)

| Kind | Definition | Description |
|---|---|---|
| Function | [`utc_now()`](../ft8_v2_import.py#L24) | - |
| Function | [`pack_bits(bits)`](../ft8_v2_import.py#L28) | - |
| Function | [`unpack_bits(blob, bit_count)`](../ft8_v2_import.py#L35) | - |
| Function | [`import_file(con, path, stats)`](../ft8_v2_import.py#L39) | - |
| Function | [`main()`](../ft8_v2_import.py#L250) | - |

### `ft8_v2_init.py`

Initialize the FT8/FT4 V2 raw telegram database.

[View source](../ft8_v2_init.py)

| Kind | Definition | Description |
|---|---|---|
| Function | [`main()`](../ft8_v2_init.py#L14) | - |

### `ft8_v2_lock.py`

Exclusive publisher lock for FT8 Analytics V2.

[View source](../ft8_v2_lock.py)

**Internal imports**

[`ft8_config.py`](../ft8_config.py)

| Kind | Definition | Description |
|---|---|---|
| Class | [`PublisherBusy`](../ft8_v2_lock.py#L18) | - |
| Function | [`publisher_lock(path=...)`](../ft8_v2_lock.py#L23) | - |
| Function | [`selftest()`](../ft8_v2_lock.py#L50) | - |

### `ft8_v2_migrate.py`

Transactional SQLite migrations for database schemas 2, 3 and 4.

[View source](../ft8_v2_migrate.py)

| Kind | Definition | Description |
|---|---|---|
| Function | [`migrate_v2_to_v3(con)`](../ft8_v2_migrate.py#L7) | - |
| Function | [`migrate_v3_to_v4(con)`](../ft8_v2_migrate.py#L134) | Upgrade schema 3 while preserving native telegrams and IDs. |

### `ft8_v2_mqtt.py`

Confirmed MQTT transport for FT8 Analytics V2.

[View source](../ft8_v2_mqtt.py)

**Internal imports**

[`ft8_config.py`](../ft8_config.py), [`ft8_v2_buffer.py`](../ft8_v2_buffer.py)

| Kind | Definition | Description |
|---|---|---|
| Class | [`MQTTTransport`](../ft8_v2_mqtt.py#L16) | - |
| Method | [`MQTTTransport.__init__(self)`](../ft8_v2_mqtt.py#L18) | - |
| Method | [`MQTTTransport.on_connect(self, client, userdata, flags, reason_code, properties)`](../ft8_v2_mqtt.py#L45) | - |
| Method | [`MQTTTransport.on_disconnect(self, client, userdata, flags, reason_code, properties)`](../ft8_v2_mqtt.py#L54) | - |
| Method | [`MQTTTransport.on_subscribe(self, client, userdata, mid, reason_codes, properties)`](../ft8_v2_mqtt.py#L60) | - |
| Method | [`MQTTTransport.on_publish(self, client, userdata, mid, reason_code, properties)`](../ft8_v2_mqtt.py#L69) | - |
| Method | [`MQTTTransport.on_message(self, client, userdata, message)`](../ft8_v2_mqtt.py#L79) | - |
| Method | [`MQTTTransport.preload_manifests(self, bases)`](../ft8_v2_mqtt.py#L96) | - |
| Method | [`MQTTTransport.read_manifest(self, base)`](../ft8_v2_mqtt.py#L167) | - |
| Method | [`MQTTTransport.__enter__(self)`](../ft8_v2_mqtt.py#L190) | - |
| Method | [`MQTTTransport.close(self)`](../ft8_v2_mqtt.py#L217) | - |
| Method | [`MQTTTransport.__exit__(self, exc_type, exc_value, traceback)`](../ft8_v2_mqtt.py#L223) | - |
| Method | [`MQTTTransport.publish(self, topic, payload, retain=...)`](../ft8_v2_mqtt.py#L226) | - |
| Function | [`selftest()`](../ft8_v2_mqtt.py#L283) | - |

### `ft8_v2_process.py`

Incremental, transactional FT8 V2 payload processing.

[View source](../ft8_v2_process.py)

**Internal imports**

[`ft8_config.py`](../ft8_config.py), [`ft8_v2_decode.py`](../ft8_v2_decode.py), [`ft8_v2_import.py`](../ft8_v2_import.py)

| Kind | Definition | Description |
|---|---|---|
| Function | [`load_index(con)`](../ft8_v2_process.py#L25) | - |
| Function | [`observed_callsigns(result)`](../ft8_v2_process.py#L41) | - |
| Function | [`register_callsigns(con, index, row, result, stats)`](../ft8_v2_process.py#L64) | - |
| Function | [`direct_callsign(result, key)`](../ft8_v2_process.py#L133) | - |
| Function | [`store_result(con, telegram_id, result)`](../ft8_v2_process.py#L142) | - |
| Function | [`process_batch(con)`](../ft8_v2_process.py#L215) | - |
| Function | [`main()`](../ft8_v2_process.py#L310) | - |

### `ft8_v2_publish.py`

Consistent MQTT snapshots for FT8 Analytics V2.

[View source](../ft8_v2_publish.py)

**Internal imports**

[`ft8_config.py`](../ft8_config.py), [`ft8_v2_aggregate.py`](../ft8_v2_aggregate.py)

| Kind | Definition | Description |
|---|---|---|
| Function | [`encode(value)`](../ft8_v2_publish.py#L22) | - |
| Function | [`make_chunks(data, snapshot, period, kind)`](../ft8_v2_publish.py#L32) | Split JSON into bounded, independently encoded chunks. |
| Nested function | [`make_chunks.package(text, index)`](../ft8_v2_publish.py#L41) | - |
| Function | [`make_dataset(data, snapshot, period, kind)`](../ft8_v2_publish.py#L80) | - |
| Function | [`verify_dataset(dataset)`](../ft8_v2_publish.py#L106) | - |
| Function | [`split_period(result)`](../ft8_v2_publish.py#L141) | - |
| Function | [`prepare(kinds=...)`](../ft8_v2_publish.py#L205) | - |
| Function | [`selftest()`](../ft8_v2_publish.py#L253) | - |
| Function | [`main()`](../ft8_v2_publish.py#L278) | - |

### `ft8_v2_publish_controller.py`

Publication controller for FT8 Analytics V2.

[View source](../ft8_v2_publish_controller.py)

**Internal imports**

[`ft8_config.py`](../ft8_config.py), [`ft8_v2_buffer.py`](../ft8_v2_buffer.py), [`ft8_v2_lock.py`](../ft8_v2_lock.py), [`ft8_v2_mqtt.py`](../ft8_v2_mqtt.py), [`ft8_v2_publish.py`](../ft8_v2_publish.py), [`ft8_v2_quality_publish.py`](../ft8_v2_quality_publish.py)

| Kind | Definition | Description |
|---|---|---|
| Function | [`run(kinds, publish=...)`](../ft8_v2_publish_controller.py#L30) | - |
| Function | [`main()`](../ft8_v2_publish_controller.py#L169) | - |

### `ft8_v2_quality.py`

Reception and decoder quality statistics for FT8 V2.

[View source](../ft8_v2_quality.py)

**Internal imports**

[`ft8_config.py`](../ft8_config.py), [`ft8_v2_decode.py`](../ft8_v2_decode.py)

| Kind | Definition | Description |
|---|---|---|
| Function | [`percentage(value, total)`](../ft8_v2_quality.py#L16) | - |
| Function | [`collect_quality(con)`](../ft8_v2_quality.py#L20) | - |
| Function | [`main()`](../ft8_v2_quality.py#L176) | - |

### `ft8_v2_quality_publish.py`

Publish FT8 V2 processing quality statistics.

[View source](../ft8_v2_quality_publish.py)

**Internal imports**

[`ft8_config.py`](../ft8_config.py), [`ft8_v2_lock.py`](../ft8_v2_lock.py), [`ft8_v2_mqtt.py`](../ft8_v2_mqtt.py), [`ft8_v2_publish.py`](../ft8_v2_publish.py), [`ft8_v2_quality.py`](../ft8_v2_quality.py)

| Kind | Definition | Description |
|---|---|---|
| Function | [`prepare_quality()`](../ft8_v2_quality_publish.py#L20) | - |
| Function | [`publish_quality(transport)`](../ft8_v2_quality_publish.py#L46) | - |
| Function | [`main()`](../ft8_v2_quality_publish.py#L58) | - |

### `ft8_v2_scheduler.py`

Central publication scheduler for FT8 Analytics V2.

[View source](../ft8_v2_scheduler.py)

**Internal imports**

[`ft8_config.py`](../ft8_config.py), [`ft8_v2_lock.py`](../ft8_v2_lock.py), [`ft8_v2_publish_controller.py`](../ft8_v2_publish_controller.py)

| Kind | Definition | Description |
|---|---|---|
| Function | [`get_intervals()`](../ft8_v2_scheduler.py#L19) | - |
| Function | [`due_kinds(deadlines, now)`](../ft8_v2_scheduler.py#L32) | - |
| Function | [`advance(deadlines, intervals, kinds, now)`](../ft8_v2_scheduler.py#L39) | - |
| Function | [`scheduler()`](../ft8_v2_scheduler.py#L52) | - |
| Function | [`selftest()`](../ft8_v2_scheduler.py#L97) | - |
| Function | [`main()`](../ft8_v2_scheduler.py#L161) | - |

## SDRangel Build Manager

### `tools/sdrangel-build/build_manager.py`

SDRangel Build Manager: isolated, pinned builds; never deploys.

[View source](../tools/sdrangel-build/build_manager.py)

| Kind | Definition | Description |
|---|---|---|
| Function | [`require(ok, message)`](../tools/sdrangel-build/build_manager.py#L23) | - |
| Function | [`sha(path)`](../tools/sdrangel-build/build_manager.py#L28) | - |
| Function | [`git(repo, *args)`](../tools/sdrangel-build/build_manager.py#L33) | - |
| Function | [`run(args, cwd=..., env=...)`](../tools/sdrangel-build/build_manager.py#L37) | - |
| Function | [`write_json(path, obj)`](../tools/sdrangel-build/build_manager.py#L41) | - |
| Function | [`plugin_inventory(prefix)`](../tools/sdrangel-build/build_manager.py#L45) | - |
| Function | [`normalized_plugins(prefix)`](../tools/sdrangel-build/build_manager.py#L50) | - |
| Function | [`clean_env()`](../tools/sdrangel-build/build_manager.py#L54) | - |
| Function | [`gitlinks(repo, commit)`](../tools/sdrangel-build/build_manager.py#L61) | - |
| Function | [`verify_submodules(source, manifest)`](../tools/sdrangel-build/build_manager.py#L74) | - |
| Function | [`clone_patched(profile, target, manifest)`](../tools/sdrangel-build/build_manager.py#L89) | - |
| Function | [`profile_path(name)`](../tools/sdrangel-build/build_manager.py#L112) | - |
| Function | [`load(name)`](../tools/sdrangel-build/build_manager.py#L119) | - |
| Function | [`workspace(name, digest)`](../tools/sdrangel-build/build_manager.py#L134) | - |
| Function | [`verify_source(source, manifest)`](../tools/sdrangel-build/build_manager.py#L140) | - |
| Function | [`prepare(profile, manifest, root)`](../tools/sdrangel-build/build_manager.py#L149) | - |
| Function | [`logged(args, log, env=...)`](../tools/sdrangel-build/build_manager.py#L159) | - |
| Function | [`stamp()`](../tools/sdrangel-build/build_manager.py#L181) | - |
| Function | [`resolve_cmake_options(manifest, install)`](../tools/sdrangel-build/build_manager.py#L185) | Resolve the installation directory for the isolated build. |
| Function | [`build(profile, manifest, root, jobs)`](../tools/sdrangel-build/build_manager.py#L198) | - |
| Function | [`is_internal_library(name)`](../tools/sdrangel-build/build_manager.py#L223) | Identify SDRangel libraries by SONAME. |
| Function | [`installed_check(prefix, manifest, logs)`](../tools/sdrangel-build/build_manager.py#L233) | - |
| Function | [`install(profile, manifest, root)`](../tools/sdrangel-build/build_manager.py#L266) | - |
| Function | [`register_profile(destination, repo, commit, patches, manifest, reference=...)`](../tools/sdrangel-build/build_manager.py#L294) | - |
| Function | [`main()`](../tools/sdrangel-build/build_manager.py#L335) | - |

### `tools/sdrangel-build/initialize_profile.py`

Register the pinned Linux reference profile using a local upstream checkout.

[View source](../tools/sdrangel-build/initialize_profile.py)

**Internal imports**

[`build_manager.py`](../tools/sdrangel-build/build_manager.py)

No function or class definitions.

## SDRangel Dependency Manager

### `tools/sdrangel-build/dependencies/dependency_build.py`

Build pinned dependencies using isolated staging directories.

[View source](../tools/sdrangel-build/dependencies/dependency_build.py)

**Internal imports**

[`dependency_manifest.py`](../tools/sdrangel-build/dependencies/dependency_manifest.py), [`dependency_model.py`](../tools/sdrangel-build/dependencies/dependency_model.py), [`dependency_source.py`](../tools/sdrangel-build/dependencies/dependency_source.py)

| Kind | Definition | Description |
|---|---|---|
| Function | [`clean_environment()`](../tools/sdrangel-build/dependencies/dependency_build.py#L20) | - |
| Function | [`run(args, cwd, env)`](../tools/sdrangel-build/dependencies/dependency_build.py#L36) | - |
| Function | [`artifact_hashes(prefix, dependency)`](../tools/sdrangel-build/dependencies/dependency_build.py#L49) | - |
| Function | [`verify_installation(prefix, name, dependency)`](../tools/sdrangel-build/dependencies/dependency_build.py#L65) | - |
| Function | [`build_dependency(root, name, dependency, jobs=..., local=..., model_archive=...)`](../tools/sdrangel-build/dependencies/dependency_build.py#L86) | Build into a fresh prefix and retain existing installations. |

### `tools/sdrangel-build/dependencies/dependency_manager.py`

Build and verify pinned SDRangel dependencies.

[View source](../tools/sdrangel-build/dependencies/dependency_manager.py)

**Internal imports**

[`dependency_build.py`](../tools/sdrangel-build/dependencies/dependency_build.py), [`dependency_manifest.py`](../tools/sdrangel-build/dependencies/dependency_manifest.py)

| Kind | Definition | Description |
|---|---|---|
| Function | [`state(root, name, dependency)`](../tools/sdrangel-build/dependencies/dependency_manager.py#L26) | - |
| Function | [`show_status(root, dependencies)`](../tools/sdrangel-build/dependencies/dependency_manager.py#L60) | - |
| Function | [`build_plan(root, selected)`](../tools/sdrangel-build/dependencies/dependency_manager.py#L84) | - |
| Function | [`execute_build(root, selected, jobs, dry_run)`](../tools/sdrangel-build/dependencies/dependency_manager.py#L103) | - |
| Function | [`main()`](../tools/sdrangel-build/dependencies/dependency_manager.py#L145) | - |

### `tools/sdrangel-build/dependencies/dependency_manifest.py`

Validate the SDRangel dependency manifest and inspect installations.

[View source](../tools/sdrangel-build/dependencies/dependency_manifest.py)

| Kind | Definition | Description |
|---|---|---|
| Function | [`require(condition, message)`](../tools/sdrangel-build/dependencies/dependency_manifest.py#L13) | - |
| Function | [`sha256(path)`](../tools/sdrangel-build/dependencies/dependency_manifest.py#L18) | - |
| Function | [`validate_hash(value, length)`](../tools/sdrangel-build/dependencies/dependency_manifest.py#L23) | - |
| Function | [`relative_path(value)`](../tools/sdrangel-build/dependencies/dependency_manifest.py#L31) | - |
| Function | [`contained_path(root, value)`](../tools/sdrangel-build/dependencies/dependency_manifest.py#L43) | - |
| Function | [`validate_repository(url)`](../tools/sdrangel-build/dependencies/dependency_manifest.py#L50) | - |
| Function | [`load_manifest(path=...)`](../tools/sdrangel-build/dependencies/dependency_manifest.py#L61) | - |
| Function | [`inspect_installation(root, name, dependency)`](../tools/sdrangel-build/dependencies/dependency_manifest.py#L137) | - |

### `tools/sdrangel-build/dependencies/dependency_model.py`

Fetch and verify the pinned RNNoise model archive.

[View source](../tools/sdrangel-build/dependencies/dependency_model.py)

**Internal imports**

[`dependency_manifest.py`](../tools/sdrangel-build/dependencies/dependency_manifest.py)

| Kind | Definition | Description |
|---|---|---|
| Function | [`verify_archive(archive, model)`](../tools/sdrangel-build/dependencies/dependency_model.py#L22) | - |
| Function | [`acquire_model(model, cache, local=...)`](../tools/sdrangel-build/dependencies/dependency_model.py#L48) | Populate a verified cache without overwriting existing files. |
| Function | [`prepare_model(source, dependency, cache, local=...)`](../tools/sdrangel-build/dependencies/dependency_model.py#L88) | Install verified model files into a fresh source checkout. |

### `tools/sdrangel-build/dependencies/dependency_source.py`

Fetch pinned dependency sources and verify local patches.

[View source](../tools/sdrangel-build/dependencies/dependency_source.py)

**Internal imports**

[`dependency_manifest.py`](../tools/sdrangel-build/dependencies/dependency_manifest.py)

| Kind | Definition | Description |
|---|---|---|
| Function | [`git(directory, *args)`](../tools/sdrangel-build/dependencies/dependency_source.py#L13) | Run Git without interactive credential prompts. |
| Function | [`checkout(repository, commit, destination, local=...)`](../tools/sdrangel-build/dependencies/dependency_source.py#L41) | Create a new checkout at an explicitly pinned commit. |
| Function | [`apply_patch(source, patch)`](../tools/sdrangel-build/dependencies/dependency_source.py#L82) | Check original tree, patch checksum and resulting tree. |
| Function | [`prepare_source(dependency, destination, local=...)`](../tools/sdrangel-build/dependencies/dependency_source.py#L115) | Prepare a fresh source tree without modifying existing sources. |

## Web dashboard tools

### `web/v2/install_vendor.py`

Reproducible browser library installation for FT8 Analytics V2.

[View source](../web/v2/install_vendor.py)

| Kind | Definition | Description |
|---|---|---|
| Function | [`verify_file(data, expected, name)`](../web/v2/install_vendor.py#L49) | - |
| Function | [`load_archive(package, cache)`](../web/v2/install_vendor.py#L57) | - |
| Function | [`main()`](../web/v2/install_vendor.py#L95) | - |

## Project maintenance

### `tools/generate_module_reference.py`

Generate the Python module and interface reference for SDRangel FT8 Analytics.

[View source](../tools/generate_module_reference.py)

| Kind | Definition | Description |
|---|---|---|
| Function | [`module_files()`](../tools/generate_module_reference.py#L34) | Return tracked Python files and include this generator itself. |
| Function | [`module_group(path)`](../tools/generate_module_reference.py#L62) | Assign a source file to its documentation section. |
| Function | [`source_link(path, line=...)`](../tools/generate_module_reference.py#L87) | Build a relative source link for the documentation directory. |
| Function | [`summary(node)`](../tools/generate_module_reference.py#L97) | Return the first non-empty line of a Python docstring. |
| Function | [`escape(value)`](../tools/generate_module_reference.py#L108) | Escape text for use in Markdown tables. |
| Function | [`function_signature(node)`](../tools/generate_module_reference.py#L119) | Render parameters while suppressing concrete default values. |
| Class | [`DefinitionVisitor`](../tools/generate_module_reference.py#L157) | Collect Python definitions and their lexical scopes. |
| Method | [`DefinitionVisitor.__init__(self)`](../tools/generate_module_reference.py#L160) | Initialize the scope stack and definition inventory. |
| Method | [`DefinitionVisitor.collect(self, node)`](../tools/generate_module_reference.py#L165) | Record a definition and recursively inspect its body. |
| Method | [`DefinitionVisitor.visit_ClassDef(self, node)`](../tools/generate_module_reference.py#L201) | Visit a class definition. |
| Method | [`DefinitionVisitor.visit_FunctionDef(self, node)`](../tools/generate_module_reference.py#L205) | Visit a synchronous function definition. |
| Method | [`DefinitionVisitor.visit_AsyncFunctionDef(self, node)`](../tools/generate_module_reference.py#L209) | Visit an asynchronous function definition. |
| Function | [`internal_imports(tree, path, files)`](../tools/generate_module_reference.py#L214) | Identify statically resolvable imports of project modules. |
| Function | [`analyze(path, files)`](../tools/generate_module_reference.py#L271) | Parse a source module without importing or executing it. |
| Function | [`render(modules)`](../tools/generate_module_reference.py#L299) | Generate a deterministic Markdown reference. |
| Function | [`write_atomic(path, text)`](../tools/generate_module_reference.py#L483) | Replace the generated document atomically. |
| Function | [`main()`](../tools/generate_module_reference.py#L510) | Generate the reference or verify an existing document. |

## Regeneration

Run from the repository root.

```bash
python3 tools/generate_module_reference.py
```

Check whether the generated reference is current.

```bash
python3 tools/generate_module_reference.py --check
```

Generator version 1.0.0

[Generator source](../tools/generate_module_reference.py)

[Project README](../README.md)

[Historical V1 source documentation](SOURCE_CODE.md)
