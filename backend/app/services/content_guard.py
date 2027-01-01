"""Integrity guard for question-bank units that received content corrections.

Bundled starter banks already contain the corrected content. Importing an older
copy of a corrected unit would silently reintroduce known mistakes, so packages
are matched against compact content digests instead of shipping the full
historical remediation manifest.
"""
from __future__ import annotations

import hashlib
import json
from typing import Any

CONTENT_REVISION = "2026-10-r6"

PROTECTED_UNIT_DIGESTS: dict[str, str] = {
    'local.english-practice.2010.unit1': 'fa80af3fe8905982f05dcf7fee2f4115d7ec14f9b3417a63804b2aa5cf19543b',
    'local.english-practice.2010.unit3': '3e9d29f963c52ee132a06f60a26eef5476234a4df697d9c92cba754391f1b23a',
    'local.english-practice.2010.unit6': '1bc88f2795b5b2279da1b1ab252e9ea3cb1c52baecac6a94610b5dc8cd21bd53',
    'local.english-practice.2011.unit1': 'd76ddae0b0566cf621ec54c4e4020521aac4ca0833169259889f5390bf7ba7dc',
    'local.english-practice.2012.unit1': 'bc38a460fdbc314eb25567b7c9fa9a870228f84f29469f96089ae2aac9534121',
    'local.english-practice.2013.unit1': '5b8d263b0354a8ebe6c7d852ecabc5dc76792d82af655a45b27d9d8323395234',
    'local.english-practice.2013.unit6': 'dba828e4ca1230b73854776bde17088bf3e930f89c51d40b11d218288ea95d39',
    'local.english-practice.2014.unit1': 'a01f14c08604c47bd5cfe82e26c2afd313027fc7ea82de7b040fa659af4d99ee',
    'local.english-practice.2014.unit4': '7b7345033e435fdcf54785fa42587f9834c984c901a3a5343fed90a8a4707387',
    'local.english-practice.2015.unit1': 'eb1c800318ead99f6eccd7415ef7ac7b1d409687c5a084ac9db2e550e19b11ee',
    'local.english-practice.2015.unit2': '2e49bc5e5969f6c916207a413bb97b16dfb6d0c9a6bbd349b1e7338d38f05ffd',
    'local.english-practice.2015.unit6': 'c9244f661edeb79857c330cf0e5cc2e2d5b49a530beb01f48411bfad32e5978b',
    'local.english-practice.2016.unit1': '37b4e73dbdb6c231cd3358c05f2b7a6f7fa791a4b00beee659dce1522292430a',
    'local.english-practice.2016.unit3': 'cadaa14ca902bac11c1198e25a0a424e6529c40b3fdda1675f3c4c93714c0fc2',
    'local.english-practice.2017.unit1': 'e087b85ac5afca2a8496e2a148851ab48b217de0f883fbc6df2dace6b0821164',
    'local.english-practice.2017.unit6': '1e29ab4cff782302a638f5fb6118c9965e645a292083c291f86eee6ba6d30fa4',
    'local.english-practice.2018.unit1': '17b72f46fbba159e8a99f3c06f48ec852605a34d0e02c994e4bed0fbabfaab8b',
    'local.english-practice.2019.unit1': 'ed11e3fbec6f241cae13c6507767965dc0469e904665935cc7f503c03fa56362',
    'local.english-practice.2020.unit1': '27516d7216c4ebe91ee52b014694b8536537b289550ac472d48da0d1495da4b7',
    'local.english-practice.2020.unit2': '15351389d11bcb7cb631065c52a793631ae186eb770b9f20ebc52b2d04eb42c8',
    'local.english-practice.2020.unit3': 'd90536a12e31c2c64fd7845f46f1e9a924a39b663ad5dc41fcbc652c78c0ab85',
    'local.english-practice.2020.unit4': '47b3fbbe37bbc0c94c164eb83e7e227cb19e2000df2cf624122a321f9a4149df',
    'local.english-practice.2020.unit5': '597324e54fc24933cebc91994a57081bea84231bae1debe9cdd020d2fa2a9d34',
    'local.english-practice.2020.unit6': '98272ca8039590a9e776667d3f6d0c7534ac9a7e94566579055e0f46b7ce414c',
    'local.english-practice.2021.unit1': '60d239951f0db3d0a58ddb9f71c566c280e36db0fd1ecbe46969a2553fe9ce0e',
    'local.english-practice.2021.unit2': '91d3aae4237d3131eebe6e19e8387bbb6020fea3a83e1df230c66571e9c0a745',
    'local.english-practice.2021.unit3': '94fb016320ee7d69eaf0f0e24ba57036c83acbc012a47b75fd40c106eaa23a3e',
    'local.english-practice.2021.unit4': 'd833de9e93bc4e6dc484dac9b9ce1de39e8b5d4ef7006b7cf6860f9762c9a2de',
    'local.english-practice.2021.unit5': '4ccb2d043981f067211d87a14b50e0c3197b0dd2f0893ba67b838911ca12a7a9',
    'local.english-practice.2021.unit6': '12d89ba98b0d3fb2ea165031ac39674401f20caeb514f72d8f1a11d205887fd9',
    'local.english-practice.2022.unit1': '121b5c30c63974c1ac56eadca41fbf2f9bac0c8b31d330f6b9f5fcb96a4db5b5',
    'local.english-practice.2022.unit2': '853019e0993f1bfa5aeedb468dd41fd82765729b33a8b319c179a98398210055',
    'local.english-practice.2022.unit3': '9f84787b66d9b16c8c39cb02d2601aacdc65ddf56a003ee5fe9326042ffdaa3e',
    'local.english-practice.2022.unit4': '052c723f61fce0ad6c8dd74fb91d431b1f2329b2669e5969f58112fefe71dc93',
    'local.english-practice.2022.unit5': '6751b3bb10e14a374130cac52dc14560394c34d00b0266c5fd3827ecf48a7e3a',
    'local.english-practice.2022.unit6': 'c2ed8918463cb1d74b3b6cc00d721c2782f2e95b1b6cdaae3fefcdf6cc85fac0',
    'local.english-practice.2023.unit1': 'c2b6e3de68b34a816ec782ecdc3a3376f96c7920b8281c51fcf9ffc86ef75733',
    'local.english-practice.2023.unit2': '1022cb83214530f9292bac47031a7dd2742583479043b01ca515f3c404edbe4a',
    'local.english-practice.2023.unit3': '397d4ef419db7b96836ca2745225266f0145110ab77a9bbd67ccf0a85ab379a4',
    'local.english-practice.2023.unit4': 'e13e54859b2458eb551f0944d100c17f5c55fd862bab99cfbc3c99e15f267c99',
    'local.english-practice.2023.unit5': '4e010890a3202044f68517571683b9528ee9b1a7bc70e7f292e36c57b77e2093',
    'local.english-practice.2024.unit1': 'a2b7c4431ec4f57646b937a601157b10b562e5fc3a4daa439c38e8537dee21d7',
    'local.english-practice.2024.unit2': '52090e0aaba12a66cb656f0f4e7bcb9cb051deb2bd03b1131e0f37bc36d37c7e',
    'local.english-practice.2024.unit3': '2489c4957925048ec74668fd85fe58ad32469e5ca55c2acd21d0d6db472d6871',
    'local.english-practice.2024.unit4': 'eed7da96c0537f90ce45dd3a3b8eb98d89d75441ab820df3a6c2826e6a2e6ec3',
    'local.english-practice.2024.unit6': '8c6e217e9c8b6666425dbfdbf4aa9eabc6fa0ebd0be9e171bbd6741257969723',
    'local.english-practice.2025.unit1': '3c9e3d305bb3495ce65411eaa7728bebc0fe9badd5a72187d4f14af3131b7b19',
    'local.english-practice.2025.unit2': '3217c7aa7ad07609365d102e5c2d020366d84d316efa59d19a1d519d4f4e6808',
    'local.english-practice.2025.unit3': '51e0c37cb2226ae81ac87cbf1e1786ea2ebf193f8e8def8a75b013258e65f3b0',
    'local.english-practice.2025.unit4': '30f5c2b446606f8c8e0cbf9aefeb3ecc3ed84df3d1d5769b3ad2e654fccf1b69',
    'local.english-practice.2025.unit5': 'e868f725a8fbeab269c3eda20eddf11a1966d1cbd0d2e6b34eebc91395705b8b',
    'local.english-practice.2026.unit1': '9eca6b1c02deab061bed68ed47fc00e3bb19de3bf2366869bf5d27af4b4b214a',
    'local.english-practice.2026.unit2': '928e5b2f41889f94884c44040eaeb1d7e50fb3432e749ed5894b87e656e089dc',
    'local.english-practice.2026.unit3': '4625c354b349fcc1b4446e6a41754ed98eedec453dcb23bbb92625d6fc464624',
    'local.english-practice.2026.unit4': '90a4b7ebf8969a0f299e2730edd619553fe7472024a51b7d46677d2ae26519c7',
    'local.english-practice.2026.unit5': 'd377e8b66b92a6fa31deafbb278ae1565bfe2426abe3d8026b950782c189fa67',
    'local.english-practice.2026.unit6': '39d60feb4a80a4d3bfc25cff7f20915111e413f045744614d5135a067cf41a2a',
}


def _digest(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def _unit_digest(unit: dict[str, Any], question_hashes: dict[str, str]) -> str:
    candidates = unit.get("candidates") or []
    if isinstance(candidates, dict):
        candidate_map = dict(candidates)
    else:
        candidate_map = {str(item.get("key")): item.get("content") for item in candidates}
    return _digest({
        "blocks": (unit.get("passage") or {}).get("blocks", []),
        "directions": unit.get("instructions", ""),
        "candidates": candidate_map,
        "fixed_slots": unit.get("fixed_slots", unit.get("fixedSlots")),
        "questions": [question.get("questionKey") for question in unit.get("questions", [])],
        "question_hashes": question_hashes,
    })


def validate_protected_units(package: dict[str, Any]) -> None:
    """Reject packages that would reintroduce superseded corrected content."""
    from .bank_pack import _question_hash

    for paper in package.get("papers", []):
        answers = paper.get("answers", {})
        for unit in paper.get("units", []):
            expected = PROTECTED_UNIT_DIGESTS.get(str(unit.get("unitKey") or ""))
            if expected is None:
                continue
            question_hashes = {
                question["questionKey"]: _question_hash(
                    unit, question, answers.get(question["questionKey"], {})
                )
                for question in unit.get("questions", [])
            }
            if _unit_digest(unit, question_hashes) != expected:
                raise ValueError("此题库包含已修正的旧内容，请使用新版题库包；现有学习记录未修改")
