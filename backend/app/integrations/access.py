from app.contexts.caregiving.domain.repositories import CareLinkRepository
from app.contexts.caregiving.infrastructure.repositories import SqlAlchemyCareLinkRepository
from app.core.deps import SessionDep


def get_care_links(session: SessionDep) -> CareLinkRepository:
    return SqlAlchemyCareLinkRepository(session)