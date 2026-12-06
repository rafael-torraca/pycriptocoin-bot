
import pytest

from pycriptocoin_bot.infrastructure.persistence.classification_states import (
    get_classification_state,
    initialize_classification_state_table,
    register_classification_evaluation,
)


@pytest.fixture
def db_path(tmp_path):
    """Cria um banco temporário para cada teste."""

    path = tmp_path / "classification_test.db"

    initialize_classification_state_table(path)

    return path


def test_creates_initial_classification(db_path):
    """A primeira avaliação estabelece a classificação inicial."""

    state, changed = register_classification_evaluation(
        db_path=db_path,
        symbol="BTCUSDT",
        classification_code="bullish",
        close_time=1000,
    )

    assert changed is False
    assert state.symbol == "BTCUSDT"
    assert state.confirmed_code == "bullish"
    assert state.candidate_code is None
    assert state.candidate_count == 0
    assert state.last_evaluated_close_time == 1000


def test_classification_requires_two_confirmations(db_path):
    """Uma nova classificação precisa aparecer em dois candles."""

    register_classification_evaluation(
        db_path=db_path,
        symbol="BTCUSDT",
        classification_code="bullish",
        close_time=1000,
    )

    first_state, first_changed = (
        register_classification_evaluation(
            db_path=db_path,
            symbol="BTCUSDT",
            classification_code="correction",
            close_time=2000,
        )
    )

    assert first_changed is False
    assert first_state.confirmed_code == "bullish"
    assert first_state.candidate_code == "correction"
    assert first_state.candidate_count == 1

    second_state, second_changed = (
        register_classification_evaluation(
            db_path=db_path,
            symbol="BTCUSDT",
            classification_code="correction",
            close_time=3000,
        )
    )

    assert second_changed is True
    assert second_state.confirmed_code == "correction"
    assert second_state.candidate_code is None
    assert second_state.candidate_count == 0


def test_same_candle_is_not_counted_twice(db_path):
    """O mesmo candle não pode gerar uma segunda confirmação."""

    register_classification_evaluation(
        db_path=db_path,
        symbol="BTCUSDT",
        classification_code="bullish",
        close_time=1000,
    )

    first_state, _ = register_classification_evaluation(
        db_path=db_path,
        symbol="BTCUSDT",
        classification_code="correction",
        close_time=2000,
    )

    repeated_state, changed = register_classification_evaluation(
        db_path=db_path,
        symbol="BTCUSDT",
        classification_code="correction",
        close_time=2000,
    )

    assert changed is False
    assert repeated_state == first_state
    assert repeated_state.candidate_count == 1
    assert repeated_state.confirmed_code == "bullish"


def test_older_candle_is_ignored(db_path):
    """Um candle antigo não pode alterar o estado."""

    initial_state, _ = register_classification_evaluation(
        db_path=db_path,
        symbol="BTCUSDT",
        classification_code="bullish",
        close_time=3000,
    )

    older_state, changed = register_classification_evaluation(
        db_path=db_path,
        symbol="BTCUSDT",
        classification_code="bearish",
        close_time=2000,
    )

    assert changed is False
    assert older_state == initial_state


def test_candidate_is_cleared_when_old_classification_returns(
    db_path,
):
    """A candidata é descartada quando o mercado volta ao estado anterior."""

    register_classification_evaluation(
        db_path=db_path,
        symbol="BTCUSDT",
        classification_code="bullish",
        close_time=1000,
    )

    register_classification_evaluation(
        db_path=db_path,
        symbol="BTCUSDT",
        classification_code="correction",
        close_time=2000,
    )

    state, changed = register_classification_evaluation(
        db_path=db_path,
        symbol="BTCUSDT",
        classification_code="bullish",
        close_time=3000,
    )

    assert changed is False
    assert state.confirmed_code == "bullish"
    assert state.candidate_code is None
    assert state.candidate_count == 0


def test_new_candidate_replaces_previous_candidate(db_path):
    """Uma nova candidata reinicia a contagem de confirmações."""

    register_classification_evaluation(
        db_path=db_path,
        symbol="BTCUSDT",
        classification_code="bullish",
        close_time=1000,
    )

    register_classification_evaluation(
        db_path=db_path,
        symbol="BTCUSDT",
        classification_code="correction",
        close_time=2000,
    )

    state, changed = register_classification_evaluation(
        db_path=db_path,
        symbol="BTCUSDT",
        classification_code="bearish",
        close_time=3000,
    )

    assert changed is False
    assert state.confirmed_code == "bullish"
    assert state.candidate_code == "bearish"
    assert state.candidate_count == 1


def test_classification_is_independent_by_symbol(db_path):
    """Cada criptomoeda mantém seu próprio estado."""

    register_classification_evaluation(
        db_path=db_path,
        symbol="BTCUSDT",
        classification_code="bullish",
        close_time=1000,
    )

    register_classification_evaluation(
        db_path=db_path,
        symbol="ETHUSDT",
        classification_code="bearish",
        close_time=1000,
    )

    bitcoin = get_classification_state(
        db_path,
        "BTCUSDT",
    )

    ethereum = get_classification_state(
        db_path,
        "ETHUSDT",
    )

    assert bitcoin is not None
    assert ethereum is not None

    assert bitcoin.confirmed_code == "bullish"
    assert ethereum.confirmed_code == "bearish"


def test_get_missing_classification_returns_none(db_path):
    """Um ativo ainda não registrado retorna None."""

    state = get_classification_state(
        db_path,
        "BTCUSDT",
    )

    assert state is None


@pytest.mark.parametrize(
    "invalid_code",
    [
        "up",
        "down",
        "unknown",
        "",
    ],
)
def test_rejects_invalid_classification(
    db_path,
    invalid_code,
):
    """Classificações desconhecidas devem ser rejeitadas."""

    with pytest.raises(ValueError):
        register_classification_evaluation(
            db_path=db_path,
            symbol="BTCUSDT",
            classification_code=invalid_code,
            close_time=1000,
        )


def test_rejects_invalid_close_time(db_path):
    """O horário do candle precisa ser positivo."""

    with pytest.raises(ValueError):
        register_classification_evaluation(
            db_path=db_path,
            symbol="BTCUSDT",
            classification_code="bullish",
            close_time=0,
        )


def test_rejects_invalid_confirmation_count(db_path):
    """A quantidade de confirmações precisa ser positiva."""

    with pytest.raises(ValueError):
        register_classification_evaluation(
            db_path=db_path,
            symbol="BTCUSDT",
            classification_code="bullish",
            close_time=1000,
            required_confirmations=0,
        )
